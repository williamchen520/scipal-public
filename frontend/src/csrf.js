/* Send the double-submit CSRF token for legacy same-origin write requests. */
(function () {
  if (window.__scipalCsrfFetchInstalled) return;
  window.__scipalCsrfFetchInstalled = true;

  const nativeFetch = window.fetch.bind(window);
  const safeMethods = new Set(["GET", "HEAD", "OPTIONS"]);

  function csrfToken() {
    const prefix = "scipal_csrf=";
    const part = document.cookie.split("; ").find((item) => item.startsWith(prefix));
    if (!part) return "";
    try {
      return decodeURIComponent(part.slice(prefix.length));
    } catch (_) {
      return "";
    }
  }

  window.fetch = function (input, init) {
    init = init || {};
    const url = typeof input === "string" ? input : (input && input.url) || "";
    let sameOrigin = true;
    try {
      sameOrigin = new URL(url, window.location.href).origin === window.location.origin;
    } catch (_) {
      sameOrigin = false;
    }
    const method = String(init.method || (input && input.method) || "GET").toUpperCase();
    if (!sameOrigin || safeMethods.has(method)) {
      return nativeFetch(input, init);
    }

    const headers = new Headers(init.headers || (input && input.headers) || undefined);
    if (!headers.has("X-CSRF-Token")) {
      const token = csrfToken();
      if (token) headers.set("X-CSRF-Token", token);
    }
    return nativeFetch(input, Object.assign({}, init, { headers }));
  };
})();
