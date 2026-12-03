// Passed to the owned app's existing CI inspector; absent from its package.
// Observe real operations without changing requests, promises or responses.
export function observeNativePrint({ app }) {
  const require = process.getBuiltinModule("node:module").createRequire(app.getAppPath() + "/main.cjs");
  const { ReportFiles } = require("./lib/report-files.cjs");
  const originalOutput = ReportFiles.prototype.output;
  const observations = [];
  globalThis.__atomFreshPrintObservations = observations;
  const classify = (value) => ["Print job canceled", "Print job failed", "Invalid printer settings", "Report surface did not load", "Object has been destroyed"].includes(value) ? value : "other";
  const failure = (observation, error) => {
    observation.exception = ["Error", "TypeError", "RangeError"].includes(error?.name) ? error.name : "other";
    observation.error_code = ["report_print_failed", "report_size", "report_encoding", "report_invalid_request", "report_integrity", "file_busy",
      "ERR_BLOCKED_BY_CLIENT", "ERR_ABORTED", "ERR_UNKNOWN_URL_SCHEME", "ERR_FAILED", "ERR_ACCESS_DENIED"].includes(error?.code) ? error.code : "other";
    observation.reason = classify(error?.message);
  };
  ReportFiles.prototype.output = function (...args) {
    const observation = { output_invoked: true, mode: ["print", "pdf"].includes(args[0]?.mode) ? args[0].mode : "other", invoked: false, callbacks: 0 };
    if (observations.length < 8) observations.push(observation);
    const originalSurface = this.createSurface;
    const observedSurface = function (...values) {
      observation.surface_requested = true;
      const result = Reflect.apply(originalSurface, this, values);
      void result.then((surface) => {
        observation.surface_loaded = true;
        surface.once("show", () => { observation.shown = true; });
        surface.once("closed", () => { observation.closed = true; });
        const contents = surface.webContents, originalPrint = contents.print;
        const observedPrint = function (...printArgs) {
          observation.invoked = true;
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
      }, (error) => { observation.surface_rejected = true; failure(observation, error); });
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
