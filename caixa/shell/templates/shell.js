/* The box's shell: the sidebar every page shares. A view of a page (People/People.html#family) is
   marked as where you are when the address names it. */
(function () {
  function mark() {
    var here = location.hash;
    if (!here) return;
    var links = document.querySelectorAll(".shell-nav a[data-section]");
    Array.prototype.forEach.call(links, function (link) {
      var href = link.getAttribute("href") || "";
      var hash = href.indexOf("#") >= 0 ? href.slice(href.indexOf("#")) : "";
      if (!hash) return;
      if (hash === here) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  }
  window.addEventListener("hashchange", mark);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mark);
  else mark();
})();
