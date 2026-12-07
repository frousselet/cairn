// SPDX-License-Identifier: AGPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 François Rousselet
/* The REST API viewer (/api/v1/docs/) : Swagger UI on the instance's own schema.
 *
 * Served from the instance (static/vendor/swagger-ui/), under the Content
 * Security Policy : no inline script, no outside origin. The online validator
 * badge is off (it would send the schema to validator.swagger.io), and a
 * request tried from the page carries the CSRF token of the session, as the
 * interface's own requests do. */
(function () {
  'use strict';
  var root = document.getElementById('swagger-ui');
  if (!root || typeof window.SwaggerUIBundle !== 'function') return;

  function csrfToken() {
    var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : '';
  }

  // An example that scrolls can be scrolled from the keyboard too : Swagger UI
  // renders it as a bare <pre>, given a place in the tab order here.
  var pending = false;
  new MutationObserver(function () {
    if (pending) return;
    pending = true;
    window.requestAnimationFrame(function () {
      pending = false;
      root.querySelectorAll('.highlight-code pre:not([tabindex])').forEach(function (pre) {
        pre.setAttribute('tabindex', '0');
      });
    });
  }).observe(root, { childList: true, subtree: true });

  window.SwaggerUIBundle({
    url: root.getAttribute('data-schema-url'),
    domNode: root,
    // No deep links : each would be a link inside the button that opens the
    // operation, a control nested in a control (WCAG 4.1.2).
    deepLinking: false,
    validatorUrl: null,
    docExpansion: 'none',
    defaultModelsExpandDepth: 0,
    tryItOutEnabled: false,
    withCredentials: true,
    requestInterceptor: function (request) {
      var method = (request.method || 'GET').toUpperCase();
      if (['GET', 'HEAD', 'OPTIONS'].indexOf(method) === -1) {
        request.headers['X-CSRFToken'] = csrfToken();
      }
      return request;
    }
  });
})();
