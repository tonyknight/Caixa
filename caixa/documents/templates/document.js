/* Documents, over the page: Open shows a document's PDF in a frame over this one, drawn by the
   browser's own viewer (at the page asked for, #page=N); Escape, a click beside it or the cross
   closes it, and Open in its own window shows it in a tab of its own. The page works without this:
   each card links to its PDF. */
(function () {
  var box = null, frame = null, away = null, title = null, summary = null, last = null;
  function open() { return box !== null && box.classList.contains("open"); }
  function key(event) {
    if (open() && event.key === "Escape") { event.preventDefault(); close(); }
  }
  function make() {
    box = document.createElement("div");
    box.className = "document-overlay";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-label", "Document");
    box.innerHTML = '<div class="do-panel"><div class="do-bar"><span class="do-title"></span>' +
      '<a class="do-away" target="_blank" rel="noopener">Open in its own window</a>' +
      '<button type="button" class="do-close" aria-label="Close">&times;</button></div>' +
      '<p class="do-summary" hidden></p><iframe title="Document"></iframe></div>';
    frame = box.querySelector("iframe");
    away = box.querySelector(".do-away");
    title = box.querySelector(".do-title");
    summary = box.querySelector(".do-summary");
    document.body.appendChild(box);
  }
  function show(link) {
    if (box === null) make();
    last = link;
    frame.src = link.href;
    away.href = link.href;
    title.textContent = link.getAttribute("data-title") || "";
    var said = link.getAttribute("data-summary") || "";  // a model's summary, marked as the model's
    summary.hidden = !said;
    summary.textContent = said ? "Summary by " + (link.getAttribute("data-summary-by") || "a model") + ": " + said : "";
    box.classList.add("open");
    document.documentElement.classList.add("do-open");
    box.querySelector(".do-close").focus();
  }
  function close() {
    box.classList.remove("open");
    document.documentElement.classList.remove("do-open");
    frame.src = "about:blank";
    if (last) last.focus();
  }
  document.addEventListener("click", function (event) {
    var target = event.target;
    if (open()) {
      if (target.closest(".do-close") || !target.closest(".do-panel")) {
        event.preventDefault();
        close();
      }
      return;
    }
    var link = target.closest ? target.closest("a.open-document") : null;
    if (!link || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    show(link);
  });
  document.addEventListener("keydown", key);
})();

/* The box's sidebar on a document page: its folds and sections open and close as on the index, and are
   kept the same way (the index's own lists of what is open and which sections are folded), so the
   pages agree. */
(function () {
  var OPEN = "caixa-index-open", keep = [];
  try { keep = JSON.parse(localStorage.getItem(OPEN) || "[]"); } catch (e) { /* (from disk, not kept) */ }
  // what only Caixa running can follow (Names to match) shows when the box is served
  var served = /^https?:$/.test(location.protocol) && location.pathname.indexOf("/box/") === 0 &&
    !/(?:^|;\s*)caixa-mode=read-only(?:;|$)/.test(document.cookie);  // (and not read-only)
  Array.prototype.forEach.call(document.querySelectorAll(".sidebar [data-served]"), function (link) { link.hidden = !served; });
  Array.prototype.forEach.call(document.querySelectorAll(".sidebar .fold"), function (button) {
    var key = button.getAttribute("data-fold");
    function set(open) {
      var list = document.querySelector('.sidebar .subs[data-for="' + key + '"]');
      button.setAttribute("aria-expanded", open ? "true" : "false");
      if (list) list.hidden = !open;
    }
    set(keep.indexOf(key) >= 0);
    button.addEventListener("click", function () {
      var open = button.getAttribute("aria-expanded") === "false";
      set(open);
      try { keep = keep.filter(function (k) { return k !== key; }); if (open) keep.push(key); localStorage.setItem(OPEN, JSON.stringify(keep)); } catch (e) { /* (from disk, not kept) */ }
    });
  });
  // the sections (Identities, Categories, Collections and the groups in it) start open; the index keeps which are folded
  var CLOSED = "caixa-index-closed", shut = [];
  try { shut = JSON.parse(localStorage.getItem(CLOSED) || "[]"); } catch (e) { /* (from disk, not kept) */ }
  Array.prototype.forEach.call(document.querySelectorAll(".sidebar .fold-section"), function (button) {
    var section = button.closest(".section"), key = section.getAttribute("data-section");
    function set(open) {
      button.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) section.removeAttribute("data-folded"); else section.setAttribute("data-folded", "");
    }
    set(shut.indexOf(key) < 0);
    button.addEventListener("click", function () {
      var open = button.getAttribute("aria-expanded") === "false";
      set(open);
      try { shut = shut.filter(function (k) { return k !== key; }); if (!open) shut.push(key); localStorage.setItem(CLOSED, JSON.stringify(shut)); } catch (e) { /* (from disk, not kept) */ }
    });
  });
})();
