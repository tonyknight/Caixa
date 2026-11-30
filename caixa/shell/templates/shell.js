/* The box's shell: the sidebar every page shares, a section's data loaded in pieces, and a list
   that keeps only the rows on screen in the page.

   - A view of a page (People/People.html#family) is marked as where you are when the address
     names it.
   - Caixa.load(key, hrefs) gives a list's rows, in the order of its pieces. From disk each piece is
     a script tag (browsers refuse to fetch local files), which calls Caixa.piece; served by caixa
     serve, each is fetched and its JSON read. A piece that cannot be read is named on the page,
     and the others' rows still come.
   - Caixa.list(container, rows, draw, rowHeight) draws only the rows on screen and a margin, at
     most 500, as the container scrolls.
   - Served (never from disk), a category or subcategory in the sidebar takes identities dropped
     on it (the drag carries application/x-caixa-identities, a JSON list of their ids) and asks
     Caixa to sort them there (people.categorize); Unassigned takes them out of every category.
   - What only Caixa running can do (data-served: Needs you's buttons, the authoring tools) is
     shown when served, and stays hidden from disk.
   - Caixa.identities(root, rows): the identities page's tiles for the view the address names
     (#all leaves out the unrecognized; #unassigned, #unrecognized, a category, or #sub-<id> with
     its own subcategories), narrowed by the filter (a name, handle or alias, accents aside) and the
     kind, sorted by name, most items or latest, with a letter rail; the tiles are rows of a
     Caixa.list. */
(function () {
  var Caixa = window.Caixa = window.Caixa || {};
  var MAX = 500, MARGIN = 20, PREFIX = "Caixa.piece(";
  var waiting = {};

  Caixa.served = function () { return /^https?:$/.test(location.protocol); };
  Caixa.inject = function (src, failed) {
    var script = document.createElement("script");
    script.src = src;
    script.onerror = failed;
    document.head.appendChild(script);
  };
  Caixa.piece = function (data) {
    var resolve = waiting[data.key + "#" + data.n];
    if (resolve) { delete waiting[data.key + "#" + data.n]; resolve(data); }
  };

  function problem(href) {
    var where = document.querySelector(".shell-main") || document.body;
    var note = where.querySelector(".shell-problem");
    if (!note) {
      note = document.createElement("p");
      note.className = "shell-problem";
      note.setAttribute("role", "alert");
      note.textContent = "Part of this list could not be read:";
      var heading = where.querySelector("h1");
      if (heading && heading.nextSibling) where.insertBefore(note, heading.nextSibling);
      else where.appendChild(note);
    }
    note.textContent += " " + href.split("/").pop();
  }

  function read(text) {
    if (text.slice(0, PREFIX.length) !== PREFIX) throw new Error("not a piece");
    return JSON.parse(text.slice(PREFIX.length, text.lastIndexOf(")")));
  }

  function one(key, href, n) {
    if (Caixa.served()) {
      return fetch(href, { credentials: "same-origin" }).then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.text();
      }).then(read);
    }
    return new Promise(function (resolve, reject) {
      waiting[key + "#" + n] = resolve;
      Caixa.inject(href, function () { delete waiting[key + "#" + n]; reject(new Error("missing")); });
    });
  }

  Caixa.load = function (key, hrefs) {
    return Promise.all(hrefs.map(function (href, index) {
      return one(key, href, index + 1).then(
        function (data) { return data.rows || []; },
        function () { problem(href); return []; }
      );
    })).then(function (parts) { return [].concat.apply([], parts); });
  };

  Caixa.list = function (container, rows, draw, rowHeight) {
    var height = rowHeight || 32;
    var spacer = document.createElement("div");
    spacer.className = "shell-rows";
    spacer.style.position = "relative";
    spacer.style.height = rows.length * height + "px";
    container.textContent = "";
    container.appendChild(spacer);
    function render() {
      var view = container.clientHeight || window.innerHeight || 800;
      var first = Math.max(0, Math.floor((container.scrollTop || 0) / height) - MARGIN);
      var last = Math.min(rows.length, first + Math.min(MAX, Math.ceil(view / height) + 2 * MARGIN));
      spacer.textContent = "";
      for (var index = first; index < last; index++) {
        var row = draw(rows[index], index);
        row.style.position = "absolute";
        row.style.top = index * height + "px";
        row.style.left = "0";
        row.style.right = "0";
        row.setAttribute("data-index", String(index));
        spacer.appendChild(row);
      }
    }
    container.addEventListener("scroll", render);
    render();
    return { render: render, rows: rows };
  };

  var IDENTITIES = "application/x-caixa-identities";
  Caixa.rpc = function (method, params) {
    return fetch("/api/caixa/rpc", {
      method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" },
      body: JSON.stringify({ method: method, params: params })
    }).then(function (response) { return response.json(); }).then(function (reply) {
      if (!reply.ok) throw new Error((reply.error && reply.error.message) || "Caixa refused.");
      return reply.result;
    });
  };
  function carries(event) {
    var types = (event.dataTransfer && event.dataTransfer.types) || [];
    return Array.prototype.indexOf.call(types, IDENTITIES) >= 0;
  }
  function targets() {
    Array.prototype.forEach.call(document.querySelectorAll(".shell-nav a[data-category]"), function (link) {
      link.addEventListener("dragover", function (event) {
        if (!Caixa.served() || !carries(event)) return;
        event.preventDefault();
        link.classList.add("drop");
      });
      link.addEventListener("dragleave", function () { link.classList.remove("drop"); });
      link.addEventListener("drop", function (event) {
        link.classList.remove("drop");
        if (!Caixa.served() || !carries(event)) return;
        event.preventDefault();
        var people = JSON.parse(event.dataTransfer.getData(IDENTITIES) || "[]");
        var sub = link.getAttribute("data-sub");
        var params = { people: people, category: link.getAttribute("data-category") || null,
                       subcategory: sub ? Number(sub) : null };
        Caixa.rpc("people.categorize", params).then(function (result) {
          document.dispatchEvent(new CustomEvent("caixa:categorized", { detail: { params: params, result: result } }));
        }, function (error) { problem(error.message); });
      });
    });
  }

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
  Caixa.reveal = function () {
    if (!Caixa.served()) return;
    Array.prototype.forEach.call(document.querySelectorAll("[data-served]"), function (element) {
      element.hidden = false;
    });
  };
  function fold(text) {
    return String(text || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  }
  var TILE = 150;
  Caixa.identities = function (root, rows) {
    var subs = JSON.parse(root.getAttribute("data-subs") || "{}");
    var tiles = root.querySelector(".identities-tiles");
    var count = root.querySelector(".identities-count");
    var filter = root.querySelector(".identities-filter");
    var state = { text: "", kind: "", sort: "name" };
    var current = [], columns = 1;
    root.classList.add("live");
    function view() { return (location.hash || "#all").slice(1) || "all"; }
    function inSub(row, id) {
      var at = row.s, guard = 0;
      while (at !== null && at !== undefined && guard++ < 10) {
        if (String(at) === id) return true;
        at = subs[String(at)];
      }
      return false;
    }
    function belongs(row) {
      var name = view();
      if (name === "all") return row.c !== "unrecognized";
      if (name === "unassigned") return row.c === "";
      if (/^sub-/.test(name)) return inSub(row, name.slice(4));
      return row.c === name;
    }
    function matches(row) {
      if (state.kind && row.k !== state.kind) return false;
      if (!state.text) return true;
      var wanted = fold(state.text);
      if (fold(row.n).indexOf(wanted) >= 0) return true;
      return (row.a || []).some(function (other) { return fold(other).indexOf(wanted) >= 0; });
    }
    function order(list) {
      if (state.sort === "items") return list.sort(function (a, b) { return (b.t || 0) - (a.t || 0); });
      if (state.sort === "latest") {
        return list.sort(function (a, b) { return ((b.y || [])[1] || 0) - ((a.y || [])[1] || 0); });
      }
      return list;  // (the rows come by name)
    }
    function initials(name) {
      return String(name).split(/\s+/).filter(Boolean).slice(0, 2).map(function (w) { return w[0]; }).join("").toUpperCase();
    }
    function tile(row) {
      var element = document.createElement(row.h ? "a" : "div");
      element.className = "tile";
      if (row.h) element.setAttribute("href", row.h);
      if (row.i !== null && row.i !== undefined) element.setAttribute("data-id", String(row.i));
      element.setAttribute("data-kind", row.k);
      var face = document.createElement("span");
      face.className = "face";
      face.setAttribute("aria-hidden", "true");
      face.textContent = initials(row.n);
      var name = document.createElement("span");
      name.className = "name";
      name.textContent = row.n;
      var meta = document.createElement("span");
      meta.className = "meta";
      meta.textContent = (row.t || 0).toLocaleString() + " items" + (row.y && row.y.length ? " · " + (row.y[0] === row.y[1] ? row.y[0] : row.y[0] + "–" + row.y[1]) : "");
      element.appendChild(face); element.appendChild(name); element.appendChild(meta);
      return element;
    }
    function render() {
      current = order(rows.filter(function (row) { return belongs(row) && matches(row); }));
      count.textContent = current.length.toLocaleString() + (current.length === 1 ? " identity" : " identities");
      columns = Math.max(1, Math.floor((tiles.clientWidth || TILE * 6) / TILE));
      var grouped = [];
      for (var at = 0; at < current.length; at += columns) grouped.push(current.slice(at, at + columns));
      Caixa.list(tiles, grouped, function (group) {
        var line = document.createElement("div");
        line.className = "tile-row";
        group.forEach(function (row) { line.appendChild(tile(row)); });
        return line;
      }, TILE);
    }
    function press(selector, button) {
      Array.prototype.forEach.call(root.querySelectorAll(selector), function (other) {
        other.setAttribute("aria-pressed", String(other === button));
      });
    }
    function jump(letter) {
      var index = -1;
      for (var n = 0; n < current.length; n++) {
        var first = fold(current[n].n).charAt(0);
        if (letter === "#" ? !/[a-z]/.test(first) : first === letter.toLowerCase()) { index = n; break; }
      }
      if (index < 0) return;
      tiles.scrollTop = Math.floor(index / columns) * TILE;
      tiles.dispatchEvent(new Event("scroll"));
    }
    if (filter) filter.addEventListener("input", function () { state.text = filter.value; render(); });
    Array.prototype.forEach.call(root.querySelectorAll("[data-kind]"), function (button) {
      button.addEventListener("click", function () { state.kind = button.getAttribute("data-kind") || ""; press("[data-kind]", button); render(); });
    });
    Array.prototype.forEach.call(root.querySelectorAll("[data-sort]"), function (button) {
      button.addEventListener("click", function () { state.sort = button.getAttribute("data-sort") || "name"; press("[data-sort]", button); render(); });
    });
    Array.prototype.forEach.call(root.querySelectorAll("[data-letter]"), function (button) {
      button.addEventListener("click", function () { jump(button.getAttribute("data-letter")); });
    });
    window.addEventListener("hashchange", render);
    render();
    return { render: render, shown: function () { return current; }, state: state, jump: jump };
  };
  function identitiesPage() {
    var root = document.querySelector(".identities[data-pieces]");
    if (!root) return;
    var pieces = JSON.parse(root.getAttribute("data-pieces") || "[]");
    if (!pieces.length) return;
    Caixa.load("identities", pieces).then(function (rows) { Caixa.identities(root, rows); });
  }

  function ready() { mark(); targets(); Caixa.reveal(); identitiesPage(); }
  window.addEventListener("hashchange", mark);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ready);
  else ready();
})();
