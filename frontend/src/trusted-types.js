/* Install a default Trusted Types policy for legacy innerHTML users. */
(function () {
  "use strict";

  if (
    !window.trustedTypes ||
    typeof window.trustedTypes.createPolicy !== "function"
  ) {
    return;
  }
  if (
    !window.DOMPurify ||
    typeof window.DOMPurify.sanitize !== "function"
  ) {
    console.error("DOMPurify is required for the Trusted Types default policy");
    return;
  }
  try {
    window.trustedTypes.createPolicy("default", {
      createHTML: function (value) {
        return window.DOMPurify.sanitize(String(value));
      },
    });
  } catch (error) {
    console.error("could not create Trusted Types default policy", error);
  }
})();
