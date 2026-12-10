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

/* The long lists past a page's first screen, from the data pieces beside it: a script tag each from
   disk (browsers refuse to fetch local files), a fetch each when served; one that cannot be read is
   named above the list. `load(list, key, done)` calls `done` with every row's HTML, in order. */
window.CaixaSocial = (function () {
  var SERVED = /^https?:$/.test(location.protocol), PREFIX = "Caixa.piece(", waiting = {};
  window.Caixa = window.Caixa || {};
  var earlier = window.Caixa.piece;
  window.Caixa.piece = function (data) {
    var key = data.key + "#" + data.n;
    if (waiting[key]) { waiting[key](data); delete waiting[key]; } else if (earlier) earlier(data);
  };
  function readPiece(body) {
    if (body.slice(0, PREFIX.length) !== PREFIX) throw new Error("not a piece");
    return JSON.parse(body.slice(PREFIX.length, body.lastIndexOf(")")));
  }
  function onePiece(key, href, n) {
    if (SERVED) {
      return fetch(href, { credentials: "same-origin", cache: "no-store" }).then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.text();
      }).then(readPiece);
    }
    return new Promise(function (resolve, reject) {
      waiting[key + "#" + n] = resolve;
      var script = document.createElement("script");
      script.src = href;
      script.onerror = function () { delete waiting[key + "#" + n]; reject(new Error("missing")); };
      document.head.appendChild(script);
    });
  }
  function problem(list, href) {
    var note = document.querySelector(".piece-problem");
    if (!note) {
      note = document.createElement("p");
      note.className = "piece-problem";
      note.setAttribute("role", "alert");
      note.textContent = "Part of this list could not be read:";
      list.parentNode.insertBefore(note, list);
    }
    note.textContent += " " + href.split("/").pop();
  }
  function load(list, key, done) {
    var hrefs = [];
    try { hrefs = JSON.parse(list.getAttribute("data-pieces") || "[]"); } catch (e) { hrefs = []; }
    if (!hrefs.length) return;
    Promise.all(hrefs.map(function (href, index) {
      return onePiece(key, href, index + 1).then(function (data) { return data.rows || []; },
                                                 function () { problem(list, href); return []; });
    })).then(function (parts) { done([].concat.apply([], parts)); });
  }
  function elements(rows) {
    var holder = document.createElement("template");
    holder.innerHTML = rows.join("");
    return Array.prototype.slice.call(holder.content.children);
  }
  return { load: load, elements: elements };
})();

/* On a Posts page: the year buttons and the heat map's cells show one year's posts (All, every year);
   the posts past the first screen come from the data pieces; a link to one post reaches it once they
   are in. */
(function () {
  var list = document.querySelector(".posts");
  if (!list) return;
  var bar = document.querySelector(".years-bar"), none = document.querySelector(".none");
  var headline = document.querySelector(".headline"), heat = document.querySelector(".heatgrid");
  var total = Number(list.getAttribute("data-total") || 0), year = "all";
  function plural(n) { return n + " post" + (n === 1 ? "" : "s"); }
  function apply() {
    var shown = 0;
    Array.prototype.forEach.call(list.querySelectorAll("article.post"), function (post) {
      var on = year === "all" || post.getAttribute("data-year") === year;
      post.hidden = !on;
      if (on) shown += 1;
    });
    if (bar) Array.prototype.forEach.call(bar.querySelectorAll("[data-year]"), function (button) {
      button.setAttribute("aria-pressed", button.getAttribute("data-year") === year ? "true" : "false");
    });
    if (heat) Array.prototype.forEach.call(heat.querySelectorAll(".c[data-year]"), function (cell) {
      cell.classList.toggle("off", year !== "all" && cell.getAttribute("data-year") !== year);
    });
    if (none) none.hidden = shown > 0;
    if (headline) headline.textContent = year === "all" ? plural(total) : plural(shown) + " in " + year;
  }
  function choose(chosen) { year = chosen; apply(); }
  if (bar) {
    bar.hidden = false;
    bar.addEventListener("click", function (event) {
      var button = event.target.closest("[data-year]");
      if (button) choose(button.getAttribute("data-year"));
    });
  }
  if (heat) heat.addEventListener("click", function (event) {
    var cell = event.target.closest(".c[data-year]");
    if (cell) choose(cell.getAttribute("data-year") === year ? "all" : cell.getAttribute("data-year"));
  });
  apply();
  window.CaixaSocial.load(list, "posts", function (rows) {
    window.CaixaSocial.elements(rows).forEach(function (post) { list.appendChild(post); });
    apply();
    var wanted = decodeURIComponent(location.hash.slice(1));  // a link to one post: it is there now
    var post = wanted && document.getElementById(wanted);
    if (post && post.hidden) choose("all");
    if (post) post.scrollIntoView({ block: "start" });
  });
})();

/* On a Photos page: a chip, or a link to `#album-<id>` (the left bar's, the dashboard's), shows one
   album; the other pictures are taken out of the page, so the lightbox goes from picture to picture
   within the album. All shows every picture. */
(function () {
  var grid = document.querySelector(".grid");
  if (!grid) return;
  var bar = document.querySelector(".albums-bar"), headline = document.querySelector(".headline");
  var tiles = Array.prototype.slice.call(grid.querySelectorAll(".attachment")), album = "all";
  var names = {};
  if (bar) Array.prototype.forEach.call(bar.querySelectorAll("[data-album]"), function (chip) {
    names[chip.getAttribute("data-album")] = chip.firstChild.textContent.trim();
  });
  function wanted() { var found = /^#album-(\d+)$/.exec(location.hash); return found ? found[1] : "all"; }
  function plural(n) { return n + " picture" + (n === 1 ? "" : "s"); }
  function apply() {
    var keep = tiles.filter(function (tile) { return album === "all" || tile.getAttribute("data-album") === album; });
    var here = document.createDocumentFragment();
    keep.forEach(function (tile) { here.appendChild(tile); });
    grid.textContent = "";
    grid.appendChild(here);
    if (bar) Array.prototype.forEach.call(bar.querySelectorAll("[data-album]"), function (chip) {
      chip.setAttribute("aria-pressed", chip.getAttribute("data-album") === album ? "true" : "false");
    });
    if (headline) headline.textContent = plural(keep.length) + (album === "all" ? "" : " in " + (names[album] || "the album"));
  }
  if (bar) {
    bar.hidden = false;
    bar.addEventListener("click", function (event) {
      var chip = event.target.closest("[data-album]");
      if (!chip) return;
      var key = chip.getAttribute("data-album");
      if (key === "all") {
        try { history.replaceState(null, "", location.pathname + location.search); } catch (e) { location.hash = ""; }
        album = "all";
        apply();
      } else {
        location.hash = "album-" + key;  // (the hash change shows it, and the link can be kept)
      }
    });
  }
  window.addEventListener("hashchange", function () { album = wanted(); apply(); });
  album = wanted();
  apply();
  window.CaixaSocial.load(grid, "photos", function (rows) {
    tiles = tiles.concat(window.CaixaSocial.elements(rows));
    apply();
  });
})();
