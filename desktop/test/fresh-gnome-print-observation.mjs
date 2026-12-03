// Passed as a standalone function to the owned app's existing CI inspector.
// Observe real native outcomes; never change options, responses or retries.
export function observeNativePrint({ app }) {
  const observations = [];
  globalThis.__atomFreshPrintObservations = observations;
  const classify = (value) => ["Print job canceled", "Print job failed", "Invalid printer settings"].includes(value) ? value : "other";
  app.on("browser-window-created", (_event, window) => {
    const contents = window.webContents, original = contents.print;
    contents.print = function (...args) {
      const observation = { invoked: true, callbacks: 0 };
      if (observations.length < 8) observations.push(observation);
      const forwarded = [...args];
      if (typeof args[1] === "function") {
        const callback = args[1];
        forwarded[1] = function (...values) {
          observation.callbacks++;
          observation.success = values[0] === true;
          observation.reason = classify(values[1]);
          return Reflect.apply(callback, this, values);
        };
      }
      try { return Reflect.apply(original, this, forwarded); }
      catch (error) {
        observation.threw = true;
        observation.exception = ["Error", "TypeError", "RangeError"].includes(error?.name) ? error.name : "other";
        observation.reason = classify(error?.message);
        throw error;
      }
    };
  });
}
