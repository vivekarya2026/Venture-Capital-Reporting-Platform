// K Street operator dashboard — minimal progressive enhancement.
// 1. Busy-state on submit buttons (generate / publish take seconds).
// 2. Publish confirmation dialog with focus trap + Escape to cancel.

(function () {
  "use strict";

  // ── Busy state on form submit ─────────────────────────────────────────
  document.addEventListener("submit", function (e) {
    var form = e.target;
    var btn = form.querySelector('[data-busy-label]');
    if (!btn) return;
    // Let the form submit normally; just reflect progress on the button.
    var label = btn.getAttribute("data-busy-label");
    setTimeout(function () {
      btn.disabled = true;
      btn.textContent = label;
    }, 0);
  });

  // ── Publish confirmation dialog ────────────────────────────────────────
  var trigger = document.getElementById("publish-trigger");
  var dialog = document.getElementById("publish-dialog");
  if (!trigger || !dialog) return;

  var cancel = document.getElementById("publish-cancel");
  var lastFocused = null;

  function focusables() {
    return dialog.querySelectorAll("button, [href], input, [tabindex]:not([tabindex='-1'])");
  }

  function openDialog() {
    lastFocused = document.activeElement;
    dialog.hidden = false;
    var f = focusables();
    if (f.length) f[0].focus();
  }

  function closeDialog() {
    dialog.hidden = true;
    if (lastFocused) lastFocused.focus();
  }

  trigger.addEventListener("click", openDialog);
  if (cancel) cancel.addEventListener("click", closeDialog);

  dialog.addEventListener("click", function (e) {
    if (e.target === dialog) closeDialog(); // click on overlay backdrop
  });

  document.addEventListener("keydown", function (e) {
    if (dialog.hidden) return;
    if (e.key === "Escape") { closeDialog(); return; }
    if (e.key === "Tab") {
      var f = focusables();
      if (!f.length) return;
      var first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  });
})();
