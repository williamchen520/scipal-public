/* Event delegation for legacy pages under a nonce-based script CSP. */
(function () {
  "use strict";

  function invoke(element, attribute, event, passValue) {
    const name = element.getAttribute(attribute);
    if (!name) return;
    const handler = window[name];
    if (typeof handler !== "function") {
      console.error("legacy action not found:", name);
      return;
    }
    if (passValue) {
      handler.call(element, element.value, event);
      return;
    }
    const arg = element.getAttribute("data-arg");
    if (arg !== null) {
      handler.call(element, arg, event);
      return;
    }
    handler.call(element, event);
  }

  function target(event, attribute) {
    const node = event.target;
    if (!node || typeof node.closest !== "function") return null;
    return node.closest("[" + attribute + "]");
  }

  document.addEventListener("click", function (event) {
    const element = target(event, "data-action-click");
    if (element) invoke(element, "data-action-click", event, false);
  });

  document.addEventListener("change", function (event) {
    const element = target(event, "data-action-change");
    if (!element) return;
    invoke(
      element,
      "data-action-change",
      event,
      element.hasAttribute("data-value"),
    );
  });
})();
