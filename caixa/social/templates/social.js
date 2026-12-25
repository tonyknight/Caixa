/* Social pages: the box's left bar on a Facebook or Instagram page. Its folds and sections open and
   close as on the index, and are kept the same way (the index's own lists of what is open and which
   sections are folded), so the pages agree; what only Caixa running can follow shows when served. */
(function () {
  // a picture of a face that is gone leaves the initials it stood over
  function gone(picture) { if (picture.closest && picture.closest(".face, .bar-face")) picture.parentNode.removeChild(picture); }
  document.addEventListener("error", function (event) { if (event.target.tagName === "IMG") gone(event.target); }, true);
  Array.prototype.forEach.call(document.querySelectorAll(".face img, .bar-face img"), function (one) { if (one.complete && !one.naturalWidth) gone(one); });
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

/* On a Friends or Followers page: the filters (matched, waiting; on Instagram followers and following).
   Served by Caixa, and not read-only, a waiting tile also takes the name of one of the box's
   identities (the best match offered first) to match it, and can be dragged onto a category in the
   left bar, which makes an identity of it there. Opened any other way, the page only shows. */
(function () {
  var gallery = document.querySelector(".people-gallery");
  if (!gallery) return;
  var filters = document.querySelector(".people-filters"), note = document.querySelector(".people-note");
  var headline = document.querySelector(".headline"), filter = "all";
  var SERVED = /^https?:$/.test(location.protocol) && location.pathname.indexOf("/box/") === 0 &&
    !/(?:^|;\s*)caixa-mode=read-only(?:;|$)/.test(document.cookie);
  var label = headline ? headline.textContent.replace(/^[\d,]+\s*/, "") : "";
  var key = gallery.getAttribute("data-key") || "friends";
  var people = [], best = {};
  function tiles() { return Array.prototype.slice.call(gallery.querySelectorAll(".tile.friend")); }
  function apply() {
    var shown = 0;
    tiles().forEach(function (tile) {
      var status = tile.getAttribute("data-status"), relations = " " + tile.getAttribute("data-relation") + " ";
      var on = filter === "all" || filter === status || relations.indexOf(" " + filter + " ") >= 0;
      tile.hidden = !on;
      if (on) shown += 1;
    });
    if (filters) Array.prototype.forEach.call(filters.querySelectorAll("[data-filter]"), function (button) {
      button.setAttribute("aria-pressed", button.getAttribute("data-filter") === filter ? "true" : "false");
    });
    if (headline) headline.textContent = shown + " " + label;
  }
  if (filters) {
    filters.hidden = false;
    filters.addEventListener("click", function (event) {
      var button = event.target.closest("[data-filter]");
      if (button) { filter = button.getAttribute("data-filter"); apply(); }
    });
  }
  function rpc(method, params) {
    return fetch("/api/caixa/rpc", { method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" },
      body: JSON.stringify({ method: method, params: params }) })
      .then(function (response) { return response.json(); })
      .then(function (reply) {
        if (!reply.ok) throw new Error((reply.error && reply.error.message) || "Caixa refused.");
        return reply.result;
      });
  }
  function say(tile, text) {
    var line = tile.querySelector(".said");
    if (!line) { line = document.createElement("span"); line.className = "said"; tile.querySelector(".who").appendChild(line); }
    line.textContent = text;
  }
  function matched(tile, name, path) {
    tile.setAttribute("data-status", "matched");
    tile.removeAttribute("draggable");
    var who = tile.querySelector(".who");
    who.textContent = "";
    var identity = document.createElement("span");
    identity.className = "identity";
    identity.textContent = name;
    var where = document.createElement("span");
    where.className = "cat";
    where.textContent = path || "";
    who.appendChild(identity);
    who.appendChild(where);
    apply();
  }
  function tools(tile) {
    if (tile.getAttribute("data-status") !== "pending" || tile.querySelector("input.match")) return;
    var found = Number(tile.getAttribute("data-found"));
    if (!found) return;
    tile.setAttribute("draggable", "true");
    var field = document.createElement("input");
    field.type = "text";
    field.className = "match";
    field.setAttribute("list", "caixa-identities");
    field.setAttribute("aria-label", "Match " + tile.getAttribute("data-name") + " to an identity");
    field.placeholder = best[found] ? "Is this " + best[found] + "?" : "An identity's name";
    field.addEventListener("keydown", function (event) {
      if (event.key !== "Enter") return;
      event.preventDefault();
      var typed = field.value.trim() || best[found] || "";
      var person = people.filter(function (p) { return p.name.toLowerCase() === typed.toLowerCase(); })[0];
      if (!person) { say(tile, typed ? "No identity is called " + typed + ": drag the tile onto a category to make one." : ""); return; }
      field.disabled = true;
      rpc("identities.match", { found: found, person: person.id }).then(function () {
        matched(tile, person.name, person.category || "");
      }, function (error) { field.disabled = false; say(tile, "Not matched: " + error.message); });
    });
    tile.querySelector(".who").appendChild(field);
  }
  // dragging a waiting tile onto a category in the left bar
  var dragged = null;
  gallery.addEventListener("dragstart", function (event) {
    var tile = event.target.closest && event.target.closest('.tile.friend[draggable="true"]');
    if (!tile) return;
    dragged = tile;
    event.dataTransfer.setData("text/plain", tile.getAttribute("data-found"));
    event.dataTransfer.effectAllowed = "move";
    document.body.classList.add("dragging");
  });
  gallery.addEventListener("dragend", function () { dragged = null; document.body.classList.remove("dragging"); });
  function target(event) {
    var link = event.target.closest ? event.target.closest(".sidebar a[data-category]") : null;
    return link && link.getAttribute("data-category") !== "unrecognized" ? link : null;
  }
  function droppable() {
    document.addEventListener("dragover", function (event) {
      var link = target(event);
      if (!link || !dragged) return;
      event.preventDefault();
      link.classList.add("drop");
    });
    document.addEventListener("dragleave", function (event) { var link = target(event); if (link) link.classList.remove("drop"); });
    document.addEventListener("drop", function (event) {
      var link = target(event);
      if (!link || !dragged) return;
      event.preventDefault();
      link.classList.remove("drop");
      var tile = dragged, category = link.getAttribute("data-category") || null, sub = link.getAttribute("data-sub");
      var params = { found: Number(tile.getAttribute("data-found")), category: category };
      if (sub) params.subcategory = Number(sub);
      rpc("identities.new", params).then(function (result) {
        var name = (result && result.name && result.name.person) || tile.getAttribute("data-name");
        matched(tile, name, link.textContent.replace(/[\d,]+\s*$/, "").trim());
      }, function (error) { say(tile, "Not made an identity: " + error.message); });
    });
  }
  apply();
  window.CaixaSocial.load(gallery, key, function (rows) {
    window.CaixaSocial.elements(rows).forEach(function (tile) { gallery.appendChild(tile); if (SERVED) tools(tile); });
    apply();
  });
  if (!SERVED) return;
  if (note) note.hidden = false;
  var source = key === "followers" ? "follower" : "friend";
  Promise.all([rpc("people.list", {}), rpc("identities.names", { source: source })]).then(function (answers) {
    people = (answers[0].people || []).filter(function (p) { return !p.owner && !p.is_owner; });
    (answers[1].names || []).forEach(function (n) { if (n.best) best[n.id] = n.best.name; });
    var list = document.createElement("datalist");
    list.id = "caixa-identities";
    people.forEach(function (p) { var option = document.createElement("option"); option.value = p.name; list.appendChild(option); });
    document.body.appendChild(list);
    tiles().forEach(tools);
    droppable();
  }, function () { /* Caixa could not be reached: the page only shows */ });
})();
