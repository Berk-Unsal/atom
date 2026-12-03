// Passed to the owned app's existing CI inspector; absent from its package.
// Observe real operations without changing requests, promises or responses.
export function observeNativePrint({ app }) {
  const require = process.getBuiltinModule("node:module").createRequire(app.getAppPath() + "/main.cjs");
  const { ReportFiles } = require("./lib/report-files.cjs");
  const originalOutput = ReportFiles.prototype.output;
  const observations = [];
  globalThis.__atomFreshPrintObservations = observations;
  delete globalThis.__atomFreshHiddenReportProbe;
  const classify = (value) => ["Print job canceled", "Print job failed", "Invalid printer settings", "Report surface did not load", "Object has been destroyed"].includes(value) ? value : "other";
  const failure = (observation, error) => {
    observation.exception = ["Error", "TypeError", "RangeError"].includes(error?.name) ? error.name : "other";
    observation.error_code = ["report_print_failed", "report_size", "report_encoding", "report_invalid_request", "report_integrity", "file_busy",
      "ERR_BLOCKED_BY_CLIENT", "ERR_ABORTED", "ERR_UNKNOWN_URL_SCHEME", "ERR_FAILED", "ERR_ACCESS_DENIED"].includes(error?.code) ? error.code : "other";
    observation.reason = classify(error?.message);
  };
  // Temporary, passive listeners only. Never replace the production request
  // filter, protocol handler, response or load promise.
  const observeLoad = (observation, rememberParent) => {
    const removers = [], contentsList = [];
    observation.load = { events: [], network: [] };
    const bounded = (list, value) => { if (list.length < 24) list.push(value); };
    const listen = (emitter, name, callback) => {
      emitter.on(name, callback); removers.push(() => emitter.removeListener(name, callback));
    };
    const protect = (callback) => (...args) => { try { callback(...args); } catch { observation.load.observer_error = true; } };
    if (typeof app.on === "function") {
      listen(app, "web-contents-created", protect((_event, contents) => {
        contentsList.push(contents);
        for (const name of ["did-start-loading", "did-stop-loading", "dom-ready", "did-finish-load", "destroyed"]) {
          listen(contents, name, () => bounded(observation.load.events, { event: name }));
        }
        listen(contents, "did-fail-load", (_event, code, _description, _url, mainFrame) => {
          bounded(observation.load.events, { event: "did-fail-load", code: Number.isInteger(code) ? code : null, main_frame: mainFrame === true });
        });
        listen(contents, "render-process-gone", (_event, details) => {
          bounded(observation.load.events, { event: "render-process-gone", reason: ["clean-exit", "abnormal-exit", "killed", "crashed", "oom", "launch-failed", "integrity-failure"].includes(details?.reason) ? details.reason : "other" });
        });
      }));
      listen(app, "browser-window-created", protect((_event, window) => rememberParent(window.getParentWindow())));
      listen(app, "session-created", protect((isolated) => {
        for (const method of ["onResponseStarted", "onCompleted", "onErrorOccurred"]) {
          isolated.webRequest[method]((details) => {
            const row = { event: method, type: ["mainFrame", "image", "font", "stylesheet"].includes(details.resourceType) ? details.resourceType : "other",
              report_scheme: details.url?.startsWith("atom-report://") === true };
            if (Number.isInteger(details.statusCode)) row.status = details.statusCode;
            if (details.error) row.error = ["net::OK", "net::ERR_ABORTED", "net::ERR_BLOCKED_BY_CLIENT", "net::ERR_FAILED", "net::ERR_UNKNOWN_URL_SCHEME"].includes(details.error) ? details.error : "other";
            bounded(observation.load.network, row);
          });
          removers.push(() => isolated.webRequest[method](null));
        }
      }));
    }
    const timer = setTimeout(protect(() => {
      observation.load.before_deadline = contentsList.slice(0, 4).map((contents) => {
        const destroyed = contents.isDestroyed();
        return destroyed ? { destroyed } : { destroyed, loading: contents.isLoading(), main_frame_loading: contents.isLoadingMainFrame(), report_scheme: contents.getURL().startsWith("atom-report://") };
      });
    }), 25_000);
    timer.unref?.();
    return () => { clearTimeout(timer); for (const remove of removers) { try { remove(); } catch { observation.load.observer_error = true; } } };
  };
  ReportFiles.prototype.output = function (...args) {
    const observation = { output_invoked: true, mode: ["print", "pdf"].includes(args[0]?.mode) ? args[0].mode : "other", invoked: false, calls: 0, callbacks: 0 };
    if (observations.length < 8) observations.push(observation);
    const originalSurface = this.createSurface;
    const observedSurface = function (...values) {
      observation.surface_requested = true;
      let parent;
      const stop = observeLoad(observation, (value) => { parent = value; });
      // Kept only in the owned main process: no HTML is serialized in receipts.
      const html = values[0];
      if (typeof html === "string") observation.html_sha256 = require("node:crypto").createHash("sha256").update(html).digest("hex");
      globalThis.__atomFreshHiddenReportProbe = async ({ BrowserWindow, session }) => {
        const receipt = { supporting_only: true, original_case_still_failed: true, show: false, background_throttling: false, timeout_ms: 30_000 };
        if (typeof html !== "string") return { ...receipt, unavailable: true };
        receipt.html_sha256 = require("node:crypto").createHash("sha256").update(html).digest("hex");
        const finish = observeLoad(receipt, () => {});
        const { createReportSurface } = require("./lib/report-surface.cjs");
        let window;
        function UnthrottledHiddenWindow(options) {
          window = new BrowserWindow({ ...options, webPreferences: { ...options.webPreferences, backgroundThrottling: false } });
          return window;
        }
        try {
          await createReportSurface({ BrowserWindow: UnthrottledHiddenWindow, session, parent, html });
          receipt.loaded = true;
        } catch (error) { receipt.loaded = false; failure(receipt, error); }
        finally { if (window && !window.isDestroyed()) window.destroy(); finish(); }
        return receipt;
      };
      let result;
      try { result = Reflect.apply(originalSurface, this, values); }
      catch (error) { stop(); throw error; }
      void result.then((surface) => {
        stop();
        observation.surface_loaded = true;
        surface.once("show", () => { observation.shown = true; });
        surface.once("closed", () => { observation.closed = true; });
        const contents = surface.webContents, originalPrint = contents.print;
        const observedPrint = function (...printArgs) {
          observation.invoked = true;
          observation.calls++;
          const forwarded = [...printArgs];
          if (typeof printArgs[1] === "function") {
            const callback = printArgs[1];
            forwarded[1] = function (...values) {
              observation.callbacks++;
              observation.success = values[0] === true;
              observation.reason = classify(values[1]);
              return Reflect.apply(callback, this, values);
            };
          }
          try { return Reflect.apply(originalPrint, this, forwarded); }
          catch (error) { observation.threw = true; failure(observation, error); throw error; }
        };
        try { contents.print = observedPrint; observation.print_observer_installed = contents.print === observedPrint; }
        catch { observation.print_observer_installed = false; }
      }, (error) => { stop(); observation.surface_rejected = true; failure(observation, error); });
      return result;
    };
    this.createSurface = observedSurface;
    const restore = () => { if (this.createSurface === observedSurface) this.createSurface = originalSurface; };
    try {
      const result = Reflect.apply(originalOutput, this, args);
      void result.then((value) => {
        observation.output_resolved = true;
        observation.canceled = value?.canceled === true;
        observation.printed = value?.printed === true;
        restore();
      }, (error) => { observation.output_rejected = true; failure(observation, error); restore(); });
      return result;
    } catch (error) { failure(observation, error); restore(); throw error; }
  };
  return { installed: true, scope: "Real ReportFiles request/surface/native Print outcomes only" };
}

// A separate diagnostic after a failed original case, never Print acceptance.
export async function probeHiddenReport(electron) {
  const probe = globalThis.__atomFreshHiddenReportProbe;
  delete globalThis.__atomFreshHiddenReportProbe;
  return typeof probe === "function" ? probe(electron) : { supporting_only: true, unavailable: true };
}
