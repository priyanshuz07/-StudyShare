// StudyShare — small progressive enhancements. Every page works without JavaScript,
// and all checks done here are repeated on the server.
(function () {
  "use strict";

  function formatBytes(n) {
    if (n < 1024) return n + " B";
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " KB";
    return (n / (1024 * 1024)).toFixed(1) + " MB";
  }

  // Dismiss notices.
  document.querySelectorAll(".toast-close").forEach(function (btn) {
    btn.addEventListener("click", function () { btn.closest(".toast").remove(); });
  });

  // Mobile menu.
  var toggle = document.querySelector(".nav-toggle");
  var nav = document.getElementById("site-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // Filter dropdowns apply immediately.
  document.querySelectorAll("select[data-autosubmit]").forEach(function (sel) {
    sel.addEventListener("change", function () { sel.form.submit(); });
  });

  // Upload: show the chosen file, check type and size before sending.
  var zone = document.querySelector("[data-dropzone]");
  if (zone) {
    var input = zone.querySelector("input[type=file]");
    var label = zone.querySelector("[data-file-label]");
    var error = document.querySelector("[data-file-error]");
    var form = document.querySelector("[data-upload-form]");
    var maxBytes = parseInt(input.getAttribute("data-max-bytes"), 10) || 10 * 1024 * 1024;

    function showError(msg) {
      var field = zone.closest(".field");
      if (field) field.classList.toggle("has-error", !!msg);
      if (!error) return;
      error.textContent = msg || "";
      error.hidden = !msg;
    }

    function check() {
      var file = input.files && input.files[0];
      if (!file) { label.textContent = ""; showError(""); return true; }
      label.textContent = file.name + " · " + formatBytes(file.size);
      if (!/\.pdf$/i.test(file.name)) { showError("Only .pdf files can be uploaded."); return false; }
      if (file.size > maxBytes) {
        showError("The file is " + formatBytes(file.size) + ". The maximum size is " + formatBytes(maxBytes) + ".");
        return false;
      }
      if (file.size === 0) { showError("The file is empty."); return false; }
      showError("");
      return true;
    }

    input.addEventListener("change", check);
    ["dragenter", "dragover"].forEach(function (evt) {
      zone.addEventListener(evt, function () { zone.classList.add("is-dragover"); });
    });
    ["dragleave", "drop"].forEach(function (evt) {
      zone.addEventListener(evt, function () { zone.classList.remove("is-dragover"); });
    });

    if (form) {
      form.addEventListener("submit", function (e) {
        if (!check()) { e.preventDefault(); input.focus(); return; }
        var btn = form.querySelector("button[type=submit]");
        if (btn) { btn.disabled = true; btn.textContent = "Uploading…"; }
      });
    }
  }
})();
