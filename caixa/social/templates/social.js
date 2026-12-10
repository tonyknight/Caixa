/* Social pages: the box's left bar on a Facebook or Instagram page. Its folds and sections open and
   close as on the index, and are kept the same way (the index's own lists of what is open and which
   sections are folded), so the pages agree; what only Caixa running can follow shows when served. */
(function () {
  var OPEN = "caixa-index-open", CLOSED = "caixa-index-closed", keep = [], shut = [];
  try { keep = JSON.parse(localStorage.getItem(OPEN) || "[]"); shut = JSON.parse(localStorage.getItem(CLOSED) || "[]"); } catch (e) { /* (from disk, not kept) */ }
  var served = /^https?:$/.test(location.protocol) && location.pathname.indexOf("/box/") === 0 &&
    !/(?:^|;\s*)caixa-mode=read-only(?:;|$)/.test(document.cookie);  // (and not read-only)
  Array.prototype.forEach.call(document.querySelectorAll(".sidebar [data-served]"), function (link) { link.hidden = !served; });
  function save(name, list) { try { localStorage.setItem(name, JSON.stringify(list)); } catch (e) { /* (from disk, not kept) */ } }
  Array.prototype.forEach.call(document.querySelectorAll(".sidebar .fold"), function (button) {
    var key = button.getAttribute("data-fold");
    function set(open) {
      var list = document.querySelector('.sidebar .subs[data-for="' + key + '"]');
      button.setAttribute("aria-expanded", open ? "true" : "false");
      if (list) list.hidden = !open;
    }
    // open when kept open, and always when this page is it or is beneath it
    set(keep.indexOf(key) >= 0 || !!button.parentNode.querySelector("a.current") ||
        !!document.querySelector('.sidebar .subs[data-for="' + key + '"] a.current'));
    button.addEventListener("click", function () {
      var open = button.getAttribute("aria-expanded") === "false";
      set(open);
      keep = keep.filter(function (k) { return k !== key; });
      if (open) keep.push(key);
      save(OPEN, keep);
    });
  });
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
      shut = shut.filter(function (k) { return k !== key; });
      if (!open) shut.push(key);
      save(CLOSED, shut);
    });
  });
})();
