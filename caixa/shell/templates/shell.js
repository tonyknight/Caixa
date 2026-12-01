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
     Caixa.list.
   - Caixa.authoring(view, root), served only: select tiles (⌘/Ctrl-click, Shift for a range, Esc
     clears) and move them to a category, set their kind, rename, merge (into the first selected),
     delete, or name a handle; drag them onto a category or onto another tile (a merge); add,
     rename (double-click) and remove subcategories in the sidebar; the work bar's Update the pages
     draws what waits.
   - Caixa.mail(root, rows): an account's conversations (newest first, as they come) in a
     Caixa.list, narrowed by one label or All.
   - Caixa.identityPage(root): an identity's or a group's page. Years and sources are toggles
     (none chosen: all), kept in the address (#years=2019,2020&sources=PDF); with nothing in the
     address the latest year is chosen. Only the chosen years' pieces are loaded; their entries
     are merged across sources, newest first, by day, 200 to a page. The calendar has a
     week-by-week row for each chosen year, or for every year.
   - Caixa.identityTools(root), served only: an identity page's Rename, Merge into… (another
     identity, by name), Kind, Category and Add a name or handle; Caixa.change makes a change and
     shows the work bar with what waits to be drawn. */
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
      return fetch(href, { credentials: "same-origin", cache: "no-store" }).then(function (response) {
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
        if (!Caixa.canChange() || !carries(event)) return;
        event.preventDefault();
        link.classList.add("drop");
      });
      link.addEventListener("dragleave", function () { link.classList.remove("drop"); });
      link.addEventListener("drop", function (event) {
        link.classList.remove("drop");
        if (!Caixa.canChange() || !carries(event)) return;
        if (Caixa.busy()) { problem("Caixa is still working; try again when it is done."); return; }
        event.preventDefault();
        var people = JSON.parse(event.dataTransfer.getData(IDENTITIES) || "[]");
        var sub = link.getAttribute("data-sub");
        var params = { people: people, category: link.getAttribute("data-category") || null,
                       subcategory: sub ? Number(sub) : null };
        Caixa.change("people.categorize", params).then(function (result) {
          if (result) document.dispatchEvent(new CustomEvent("caixa:categorized", { detail: { params: params, result: result } }));
        });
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
  // Changes need Caixa running and a box not opened read-only (`caixa serve --read-only`): the
  // page asks once (box.status) before it shows any tool. Caixa refuses a change itself anyway.
  Caixa.writable = true;
  if (Caixa.__watching) Caixa.__watching.stop();  // (one page's watch: none is carried over)
  Caixa.canChange = function () { return Caixa.served() && Caixa.writable; };
  Caixa.reveal = function () {
    if (!Caixa.canChange()) return;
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
    var current = [], columns = 1, decorators = [];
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
      decorators.forEach(function (decorate) { decorate(element, row); });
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
    return { render: render, shown: function () { return current; }, state: state, jump: jump,
             decorate: function (decorate) { decorators.push(decorate); render(); } };
  };

  function key(row) { return row.i !== null && row.i !== undefined ? row.i : "h:" + (row.x || {}).identifier; }
  Caixa.authoring = function (view, root) {
    if (!Caixa.canChange()) return null;
    var picked = {}, anchor = null, busy = false;
    var bar = document.querySelector(".workbar");
    function selected() {
      return view.shown().filter(function (row) { return picked[key(row)]; }).map(key);
    }
    function rowsPicked() { return view.shown().filter(function (row) { return picked[key(row)]; }); }
    function people() { return rowsPicked().filter(function (r) { return r.i !== null && r.i !== undefined; }).map(function (r) { return r.i; }); }
    function say() {
      var note = root.querySelector(".identities-authoring .picked");
      var n = selected().length;
      if (note) note.textContent = n ? n.toLocaleString() + " selected" : "";
    }
    function clear() { picked = {}; anchor = null; say(); view.render(); }
    function waiting() {
      return Caixa.rpc("pages.pending", {}).then(function (pending) {
        if (!bar || !pending || !pending.changes) return;
        bar.hidden = false;
        var what = bar.querySelector(".what");
        if (what) what.textContent = pending.changes.toLocaleString() + (pending.changes === 1 ? " change waits" : " changes wait") + " to be drawn.";
      }, function () {});
    }
    function change(method, params) {
      if (busy) return Promise.resolve(null);
      if (!Caixa.canChange()) { problem("This box is open read-only."); return Promise.resolve(null); }
      if (Caixa.busy()) { problem("Caixa is still working; try again when it is done."); return Promise.resolve(null); }
      busy = true;
      return Caixa.rpc(method, params).then(function (result) {
        busy = false;
        document.dispatchEvent(new CustomEvent("caixa:changed", { detail: { method: method, params: params, result: result } }));
        return waiting().then(function () { return result; });
      }, function (error) { busy = false; problem(error.message); return null; });
    }
    function changes(list) {  // one after another (a merge of several)
      return list.reduce(function (chain, call) {
        return chain.then(function () { return change(call[0], call[1]); });
      }, Promise.resolve(null));
    }
    view.decorate(function (element, row) {
      element.classList.toggle("selected", !!picked[key(row)]);
      element.setAttribute("draggable", "true");
    });
    var tiles = root.querySelector(".identities-tiles");
    tiles.addEventListener("click", function (event) {
      var element = event.target.closest && event.target.closest(".tile");
      if (!element) return;
      var shown = view.shown();
      var index = Array.prototype.indexOf.call(tiles.querySelectorAll(".tile"), element);
      var name = element.querySelector(".name").textContent;
      var row = shown.filter(function (r) { return r.n === name; })[0];
      if (!row) return;
      var at = shown.indexOf(row);
      if (event.metaKey || event.ctrlKey) {
        event.preventDefault();
        if (picked[key(row)]) delete picked[key(row)]; else picked[key(row)] = true;
        anchor = at;
      } else if (event.shiftKey && anchor !== null) {
        event.preventDefault();
        var from = Math.min(anchor, at), to = Math.max(anchor, at);
        for (var n = from; n <= to; n++) picked[key(shown[n])] = true;
      } else if (selected().length) {
        event.preventDefault();
        picked = {}; picked[key(row)] = true; anchor = at;
      } else { return; }
      say();
      view.render();
      return index;
    });
    tiles.addEventListener("dragstart", function (event) {
      var element = event.target.closest && event.target.closest(".tile");
      if (!element || !event.dataTransfer) return;
      var name = element.querySelector(".name").textContent;
      var row = view.shown().filter(function (r) { return r.n === name; })[0];
      if (row && !picked[key(row)]) { picked = {}; picked[key(row)] = true; }
      event.dataTransfer.setData(IDENTITIES, JSON.stringify(people()));
    });
    tiles.addEventListener("dragover", function (event) {
      if (carries(event) && event.target.closest && event.target.closest(".tile")) event.preventDefault();
    });
    tiles.addEventListener("drop", function (event) {
      var element = event.target.closest && event.target.closest(".tile");
      if (!element || !carries(event)) return;
      event.preventDefault();
      var name = element.querySelector(".name").textContent;
      var target = view.shown().filter(function (r) { return r.n === name; })[0];
      if (!target || target.i === null || target.i === undefined) return;
      var sources = JSON.parse(event.dataTransfer.getData(IDENTITIES) || "[]").filter(function (id) { return id !== target.i; });
      changes(sources.map(function (id) { return ["people.merge", { source: id, target: target.i }]; })).then(clear);
    });
    // Box selection: a drag that starts on empty space draws a box; the tiles it touches are
    // selected (with ⌘ or Ctrl, added to those already selected).
    var marquee = null;
    tiles.addEventListener("mousedown", function (event) {
      if (event.button !== 0 || (event.target.closest && event.target.closest(".tile"))) return;
      var area = tiles.getBoundingClientRect();
      marquee = { x: event.clientX, y: event.clientY, keep: event.metaKey || event.ctrlKey ? Object.assign({}, picked) : {},
                  box: document.createElement("div"), area: area };
      marquee.box.className = "marquee";
      tiles.appendChild(marquee.box);
      event.preventDefault();
    });
    document.addEventListener("mousemove", function (event) {
      if (!marquee) return;
      var left = Math.min(marquee.x, event.clientX), right = Math.max(marquee.x, event.clientX);
      var top = Math.min(marquee.y, event.clientY), bottom = Math.max(marquee.y, event.clientY);
      var area = tiles.getBoundingClientRect();
      marquee.box.style.left = (left - area.left + tiles.scrollLeft) + "px";
      marquee.box.style.top = (top - area.top + tiles.scrollTop) + "px";
      marquee.box.style.width = (right - left) + "px";
      marquee.box.style.height = (bottom - top) + "px";
      picked = Object.assign({}, marquee.keep);
      var shown = view.shown();
      Array.prototype.forEach.call(tiles.querySelectorAll(".tile"), function (element) {
        var r = element.getBoundingClientRect();
        if (r.right < left || r.left > right || r.bottom < top || r.top > bottom) return;
        var name = element.querySelector(".name").textContent;
        var row = shown.filter(function (x) { return x.n === name; })[0];
        if (row) picked[key(row)] = true;
      });
      Array.prototype.forEach.call(tiles.querySelectorAll(".tile"), function (element) {
        var name = element.querySelector(".name").textContent;
        var row = shown.filter(function (x) { return x.n === name; })[0];
        element.classList.toggle("selected", !!(row && picked[key(row)]));
      });
      say();
    });
    document.addEventListener("mouseup", function () {
      if (!marquee) return;
      marquee.box.remove();
      marquee = null;
      view.render();
    });
    document.addEventListener("keydown", function (event) { if (event.key === "Escape") clear(); });
    function on(selector, act) {
      Array.prototype.forEach.call(root.querySelectorAll(selector), function (button) {
        button.addEventListener("click", function () { act(button); });
      });
    }
    on("[data-move]", function (button) {
      if (!people().length) return;
      change("people.categorize", { people: people(), category: button.getAttribute("data-move") || null, subcategory: null });
    });
    on("[data-set-kind]", function (button) {
      if (!people().length) return;
      change("people.kind", { people: people(), kind: button.getAttribute("data-set-kind") });
    });
    on('[data-act="rename"]', function () {
      var who = rowsPicked().filter(function (r) { return r.i !== null && r.i !== undefined; });
      if (who.length !== 1) return;
      var name = window.prompt("A new name for " + who[0].n, who[0].n);
      if (name && name.trim() && name.trim() !== who[0].n) change("people.rename", { person: who[0].i, name: name.trim() });
    });
    on('[data-act="merge"]', function () {
      var ids = people();
      if (ids.length < 2) return;
      changes(ids.slice(1).map(function (id) { return ["people.merge", { source: id, target: ids[0] }]; })).then(clear);
    });
    on('[data-act="delete"]', function () {
      var rows = rowsPicked();
      if (!rows.length || !window.confirm("Take " + rows.length + (rows.length === 1 ? " identity" : " identities") + " out of the box for good?")) return;
      change("people.delete", { people: people(), handles: rows.filter(function (r) { return r.x; }).map(function (r) { return r.x; }) }).then(clear);
    });
    on('[data-act="name"]', function () {
      var handle = rowsPicked().filter(function (r) { return r.x; })[0];
      if (!handle) return;
      var name = window.prompt("Who is " + handle.n + "?", "");
      if (name && name.trim()) change("people.link", { service: handle.x.service, identifier: handle.x.identifier, person: name.trim() }).then(clear);
    });
    Array.prototype.forEach.call(document.querySelectorAll(".shell-nav .sub-add"), function (button) {
      button.addEventListener("click", function () {
        var name = window.prompt("The new subcategory's name", "");
        var parent = button.getAttribute("data-parent");
        if (name && name.trim()) change("people.subcategory.add", { category: button.getAttribute("data-category"), name: name.trim(), parent: parent ? Number(parent) : null });
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll(".shell-nav .sub-remove"), function (button) {
      button.addEventListener("click", function () {
        if (window.confirm("Remove this subcategory? The identities in it stay in its category.")) change("people.subcategory.delete", { id: Number(button.getAttribute("data-sub")) });
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll(".shell-nav a[data-sub]"), function (link) {
      link.addEventListener("dblclick", function (event) {
        event.preventDefault();
        var name = window.prompt("Rename this subcategory", link.firstChild ? link.firstChild.textContent : "");
        if (name && name.trim()) change("people.subcategory.rename", { id: Number(link.getAttribute("data-sub")), name: name.trim() });
      });
    });
    if (bar) {
      var update = bar.querySelector(".update");
      if (update) update.addEventListener("click", function () {
        Caixa.rpc("people.update", {}).then(afterUpdate, function (error) { problem(error.message); });
      });
    }
    return { selected: selected, clear: clear };
  };
  Caixa.mail = function (root, rows) {
    var list = root.querySelector(".mail-rows");
    var label = "";
    var current = rows;
    function row(mail) {
      var line = document.createElement("div");
      line.className = "mail-row";
      var when = document.createElement("span");
      when.className = "when";
      when.textContent = mail.d;
      var link = document.createElement("a");
      link.setAttribute("href", mail.h);
      link.textContent = mail.t || "(no subject)";
      var who = document.createElement("span");
      who.className = "person";
      who.textContent = mail.p;
      var count = document.createElement("span");
      count.className = "count";
      count.textContent = mail.n + (mail.n === 1 ? " mail" : " mails");
      line.appendChild(when); line.appendChild(link); line.appendChild(who); line.appendChild(count);
      return line;
    }
    function render() {
      current = label ? rows.filter(function (mail) { return (mail.l || []).indexOf(label) >= 0; }) : rows;
      Caixa.list(list, current, row, 36);
    }
    Array.prototype.forEach.call(root.querySelectorAll("[data-label]"), function (button) {
      button.addEventListener("click", function () {
        label = button.getAttribute("data-label") || "";
        Array.prototype.forEach.call(root.querySelectorAll("[data-label]"), function (other) {
          other.setAttribute("aria-pressed", String(other === button));
        });
        render();
      });
    });
    render();
    return { render: render, shown: function () { return current; } };
  };
  function mailPage() {
    var root = document.querySelector(".mail-account[data-pieces]");
    if (!root) return;
    var pieces = JSON.parse(root.getAttribute("data-pieces") || "[]");
    if (!pieces.length) return;
    Caixa.load("conversations", pieces).then(function (rows) { Caixa.mail(root, rows); });
  }

  var PAGE = 200;
  Caixa.identityPage = function (root) {
    if (root.__identityPage) return root.__identityPage;
    var manifest = JSON.parse(root.getAttribute("data-identity") || "{}");
    var everyYear = (manifest.years || []).map(function (y) { return String(y.year); });
    var state = { years: [], sources: [] }, loaded = {}, current = [], at = 0;
    var box = root.querySelector(".identity-entries"), calendar = root.querySelector(".identity-calendar");
    var chips = root.querySelector(".identity-chips");
    root.classList.add("live");
    function readAddress() {
      var hash = location.hash.slice(1), found = {};
      if (!hash) return false;
      hash.split("&").forEach(function (part) {
        var pair = part.split("=");
        found[pair[0]] = decodeURIComponent(pair[1] || "");
      });
      if (!("years" in found) && !("sources" in found)) return false;
      state.years = (found.years || "").split(",").filter(Boolean);
      state.sources = (found.sources || "").split(",").filter(Boolean);
      return true;
    }
    function writeAddress() {
      var parts = [];
      if (state.years.length) parts.push("years=" + state.years.join(","));
      if (state.sources.length) parts.push("sources=" + state.sources.map(encodeURIComponent).join(","));
      history.replaceState(null, "", parts.length ? "#" + parts.join("&") : location.pathname + location.search);
    }
    function chosen() { return state.years.length ? state.years : everyYear; }
    function year(name) {
      if (loaded[name]) return loaded[name];
      var groups = {};
      ((manifest.pieces || {})[name] || []).forEach(function (href) {
        var found = href.split("/").pop().match(/^(.*)-(\d+)\.js$/);
        if (found) (groups[found[1]] = groups[found[1]] || []).push([Number(found[2]), href]);
      });
      loaded[name] = Promise.all(Object.keys(groups).map(function (key) {
        return Caixa.load(key, groups[key].sort(function (a, b) { return a[0] - b[0]; }).map(function (x) { return x[1]; }));
      })).then(function (parts) { return [].concat.apply([], parts); });
      return loaded[name];
    }
    function weeksOf(name, rows) {
      var weeks = (manifest.weeks || {})[name];
      if (weeks) return weeks;
      weeks = [];
      for (var n = 0; n < 54; n++) weeks.push(0);
      rows.forEach(function (row) {
        if (String(row.t).slice(0, 4) === name) weeks[weekOf(row)] += 1;
      });
      return weeks;
    }
    function weekOf(row) {  // the week of its year, Monday first, as the manifest counts them (%W)
      var name = String(row.t).slice(0, 4);
      var day = new Date(String(row.t).slice(0, 10) + "T00:00:00Z"), start = new Date(name + "-01-01T00:00:00Z");
      var days = Math.floor((day - start) / 864e5), first = (8 - start.getUTCDay()) % 7;  // its first Monday
      return Math.max(0, Math.min(53, days < first ? 0 : 1 + Math.floor((days - first) / 7)));
    }
    function jump(name, week) {  // a week in the calendar: its year shown, and its first entry
      var go = function () {
        var index = -1;
        for (var n = 0; n < current.length; n++) {
          if (String(current[n].t).slice(0, 4) === name && weekOf(current[n]) === week) { index = n; break; }
        }
        if (index < 0) return;
        at = Math.floor(index / PAGE);
        drawEntries();
        var found = box && box.querySelector('[data-index="' + index + '"]');
        if (found) { found.classList.add("jumped"); if (found.scrollIntoView) found.scrollIntoView({ block: "start" }); }
      };
      if (state.years.length && state.years.indexOf(name) < 0) { state.years.push(name); return refresh().then(go); }
      go();
      return Promise.resolve();
    }
    function drawCalendar(rows) {
      if (!calendar) return;
      calendar.textContent = "";
      chosen().slice().sort().reverse().forEach(function (name) {
        var line = document.createElement("div");
        line.className = "cal-row";
        var label = document.createElement("span");
        label.className = "cal-year";
        label.textContent = name;
        line.appendChild(label);
        var weeks = weeksOf(name, rows), top = Math.max.apply(null, weeks.concat([1]));
        weeks.forEach(function (count, week) {
          var cell = document.createElement("span");
          cell.className = "cal-week l" + (count ? Math.min(4, 1 + Math.floor(3 * count / top)) : 0);
          cell.title = name + ", week " + week + ": " + count;
          if (count) {
            cell.setAttribute("role", "button");
            cell.setAttribute("tabindex", "0");
            cell.addEventListener("click", function () { jump(name, week); });
          }
          line.appendChild(cell);
        });
        calendar.appendChild(line);
      });
    }
    function drawEntries() {
      if (!box) return;
      box.textContent = "";
      var page = current.slice(at * PAGE, (at + 1) * PAGE), day = null;
      page.forEach(function (row, n) {
        if (row.day !== day) {
          day = row.day;
          var heading = document.createElement("h3");
          heading.className = "date-separator";
          heading.textContent = row.label || row.day;
          box.appendChild(heading);
        }
        var holder = document.createElement("div");
        holder.className = "entry-holder";
        holder.setAttribute("data-source", row.source);
        holder.setAttribute("data-index", String(at * PAGE + n));
        holder.innerHTML = row.html;  // (drawn by Chattr's and Caixa's templates: everything escaped)
        box.appendChild(holder);
      });
      [["Newer", at > 0, -1], ["Older", (at + 1) * PAGE < current.length, 1]].forEach(function (nav) {
        if (!nav[1]) return;
        var button = document.createElement("button");
        button.type = "button"; button.className = "pill page-" + nav[0].toLowerCase(); button.textContent = nav[0];
        button.addEventListener("click", function () { at += nav[2]; drawEntries(); });
        box.appendChild(button);
      });
    }
    function press() {
      Array.prototype.forEach.call(root.querySelectorAll("[data-year]"), function (b) {
        b.setAttribute("aria-pressed", String(state.years.indexOf(b.getAttribute("data-year")) >= 0));
      });
      Array.prototype.forEach.call(root.querySelectorAll("[data-source]"), function (b) {
        b.setAttribute("aria-pressed", String(state.sources.indexOf(b.getAttribute("data-source")) >= 0));
      });
    }
    function refresh() {
      press();
      writeAddress();
      var years = chosen().slice();
      return Promise.all(years.map(year)).then(function (parts) {
        var rows = [].concat.apply([], parts);
        current = rows.filter(function (row) { return !state.sources.length || state.sources.indexOf(row.source) >= 0; })
          .sort(function (a, b) { return String(b.t).localeCompare(String(a.t)); });
        at = 0;
        drawCalendar(rows);
        drawEntries();
        if (chips) chips.textContent = (state.years.length ? state.years.join(", ") : "Every year") + " · " +
          (state.sources.length ? state.sources.join(", ") : "every source") + " · " + current.length.toLocaleString() + " entries";
      });
    }
    function toggle(list, value) {
      var at = list.indexOf(value);
      if (at >= 0) list.splice(at, 1); else list.push(value);
      list.sort();
    }
    Array.prototype.forEach.call(root.querySelectorAll("[data-year]"), function (b) {
      b.addEventListener("click", function () { toggle(state.years, b.getAttribute("data-year")); refresh(); });
    });
    Array.prototype.forEach.call(root.querySelectorAll("[data-source]"), function (b) {
      b.addEventListener("click", function () { toggle(state.sources, b.getAttribute("data-source")); refresh(); });
    });
    Array.prototype.forEach.call(root.querySelectorAll("[data-all]"), function (b) {
      b.addEventListener("click", function () { state[b.getAttribute("data-all")] = []; refresh(); });
    });
    var reset = root.querySelector(".reset");
    if (reset) reset.addEventListener("click", function () { state.years = []; state.sources = []; refresh(); });
    if (!readAddress()) state.years = everyYear.length ? [everyYear[everyYear.length - 1]] : [];
    root.__identityPage = { ready: refresh(), state: state, refresh: refresh, jump: jump, shown: function () { return current; } };
    return root.__identityPage;
  };

  // While Caixa is working (an import, a redraw), changes wait: the work bar says what it is doing,
  // and the page takes changes again once Caixa is idle (the pages it drew are then read again).
  Caixa.afterWork = function () { location.reload(); };  // what Caixa drew meanwhile
  Caixa.busy = function () { return document.body.classList.contains("caixa-working"); };
  Caixa.working = function (every) {
    if (!Caixa.canChange() || Caixa.__watching) return Caixa.__watching || null;
    var was = false;
    function look() {
      return Caixa.rpc("jobs.list", {}).then(function (jobs) {
        var active = (Array.isArray(jobs) ? jobs : []).filter(function (j) { return j.status === "queued" || j.status === "running"; });
        var bar = document.querySelector(".workbar");
        document.body.classList.toggle("caixa-working", active.length > 0);
        if (active.length) {
          was = true;
          if (bar) {
            bar.hidden = false;
            var what = bar.querySelector(".what");
            var job = active[0];
            if (what) what.textContent = "Caixa is working" + (job.message ? ": " + job.message : "") + ". Changes wait until it is done.";
            var update = bar.querySelector(".update");
            if (update) update.disabled = true;
          }
        } else if (was) {
          was = false;
          if (bar) {
            bar.hidden = true;
            var button = bar.querySelector(".update");
            if (button) button.disabled = false;
          }
          document.dispatchEvent(new CustomEvent("caixa:idle"));
          Caixa.afterWork();
        }
        return active.length;
      }, function () { return 0; });
    }
    var timer = setInterval(look, every || 1500);
    Caixa.__watching = { look: look, stop: function () { clearInterval(timer); Caixa.__watching = null; } };
    look();
    return Caixa.__watching;
  };

  // Update the pages asked: Caixa's work is looked at once (the bar says what it does), or the
  // bar goes when there is nothing to watch.
  function afterUpdate() {
    var bar = document.querySelector(".workbar");
    if (Caixa.__watching) return Caixa.__watching.look();
    if (bar) bar.hidden = true;
  }
  Caixa.change = function (method, params) {
    if (!Caixa.canChange()) { problem("This box is open read-only."); return Promise.resolve(null); }
    if (Caixa.busy()) { problem("Caixa is still working; try again when it is done."); return Promise.resolve(null); }
    return Caixa.rpc(method, params).then(function (result) {
      return Caixa.rpc("pages.pending", {}).then(function (pending) {
        var bar = document.querySelector(".workbar");
        if (bar && pending && pending.changes) {
          bar.hidden = false;
          var what = bar.querySelector(".what");
          if (what) what.textContent = pending.changes.toLocaleString() + (pending.changes === 1 ? " change waits" : " changes wait") + " to be drawn.";
        }
        return result;
      }, function () { return result; });
    }, function (error) { problem(error.message); return null; });
  };
  function workbar() {
    var bar = document.querySelector(".workbar");
    var update = bar && bar.querySelector(".update");
    if (!update || update.__wired) return;
    update.__wired = true;
    update.addEventListener("click", function () {
      Caixa.rpc("people.update", {}).then(afterUpdate, function (error) { problem(error.message); });
    });
  }
  Caixa.identityTools = function (root) {
    if (!Caixa.canChange()) return null;
    if (root.__identityTools) return root.__identityTools;
    var manifest = JSON.parse(root.getAttribute("data-identity") || "{}");
    if (manifest.id === undefined || manifest.id === null) return null;
    var id = manifest.id;
    function on(selector, act) {
      Array.prototype.forEach.call(root.querySelectorAll(selector), function (button) {
        button.addEventListener("click", function () { act(button); });
      });
    }
    on('[data-tool="rename"]', function () {
      var name = window.prompt("A new name for " + manifest.name, manifest.name);
      if (name && name.trim() && name.trim() !== manifest.name) Caixa.change("people.rename", { person: id, name: name.trim() });
    });
    on('[data-tool="merge"]', function () {
      var name = window.prompt("Merge " + manifest.name + " into which identity? (their name)", "");
      if (!name || !name.trim()) return;
      Caixa.rpc("people.list", {}).then(function (listed) {
        var wanted = fold(name.trim());
        var target = (listed.people || []).filter(function (p) { return fold(p.name) === wanted && p.id !== id; })[0];
        if (!target) { problem("No identity is named " + name.trim() + "."); return; }
        Caixa.change("people.merge", { source: id, target: target.id });
      }, function (error) { problem(error.message); });
    });
    on("[data-kind-to]", function (button) { Caixa.change("people.kind", { people: [id], kind: button.getAttribute("data-kind-to") }); });
    on("[data-category-to]", function (button) {
      Caixa.change("people.categorize", { people: [id], category: button.getAttribute("data-category-to") || null, subcategory: null });
    });
    on('[data-tool="add-name"]', function () {
      var value = window.prompt("A phone, an address, a username or another name for " + manifest.name, "");
      if (value && value.trim()) Caixa.change("people.link", { service: "", identifier: value.trim(), person: id });
    });
    workbar();
    root.__identityTools = { id: id };
    return root.__identityTools;
  };

  var FROM = { author: "PDF author", filename_tag: "Tag in a file name", photo_tag: "Tag on a photo",
               video_tag: "Tag in a video's name", handle: "Handle" };
  Caixa.namesToMatch = function (root) {
    if (!Caixa.canChange()) return null;
    if (root.__namesToMatch) return root.__namesToMatch;
    var list = root.querySelector(".names-rows");
    var count = root.querySelector(".names-count");
    var state = { source: "", names: [] };
    Array.prototype.forEach.call(root.querySelectorAll(".names-drawn, .names-note, .empty"), function (el) { el.hidden = true; });
    function button(label, act, extra) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "pill"; b.textContent = label; b.setAttribute("data-do", act);
      if (extra) b.title = extra;
      return b;
    }
    function decide(name, method, params) {
      return Caixa.change(method, params).then(function (result) {
        if (!result || !result.name) return;
        state.names = state.names.map(function (n) { return n.id === name.id ? result.name : n; });
        draw();
      });
    }
    function another(name) {
      var wanted = window.prompt("Match " + name.name + " to which identity? (their name)", "");
      if (!wanted || !wanted.trim()) return;
      Caixa.rpc("people.list", {}).then(function (listed) {
        var key = fold(wanted.trim());
        var target = (listed.people || []).filter(function (p) { return fold(p.name) === key; })[0];
        if (!target) { problem("No identity is named " + wanted.trim() + "."); return; }
        decide(name, "identities.match", { found: name.id, person: target.id });
      }, function (error) { problem(error.message); });
    }
    function row(name) {
      var li = document.createElement("li");
      li.setAttribute("data-found", name.id);
      li.setAttribute("data-source", name.source);
      var title = document.createElement("span");
      title.className = "name"; title.textContent = name.name;
      var from = document.createElement("span");
      from.className = "from"; from.textContent = FROM[name.source] || name.source;
      var items = document.createElement("span");
      items.className = "items"; items.textContent = name.items.toLocaleString() + (name.items === 1 ? " item" : " items");
      li.appendChild(title); li.appendChild(from); li.appendChild(items);
      var said = document.createElement("span");
      said.className = "decision";
      if (name.status !== "pending") {
        said.textContent = name.status === "tag" ? "Kept as a tag" : "Matched to " + (name.person || "an identity");
        li.appendChild(said);
        var undo = button("Undo", "undo");
        undo.addEventListener("click", function () { decide(name, "identities.undo", { found: name.id }); });
        li.appendChild(undo);
        return li;
      }
      if (name.best) {
        said.className = "best";
        said.textContent = "Best match: " + name.best.name + " (" + name.best.reason + ")";
        li.appendChild(said);
        var match = button("Match", "match", "Match to " + name.best.name);
        match.addEventListener("click", function () { decide(name, "identities.match", { found: name.id, person: name.best.person_id }); });
        li.appendChild(match);
      }
      var other = button("Another…", "another");
      other.addEventListener("click", function () { another(name); });
      li.appendChild(other);
      var kind = document.createElement("select");
      kind.className = "kind"; kind.setAttribute("aria-label", "The new identity's kind");
      [["person", "Person"], ["business", "Business"], ["organization", "Organization"]].forEach(function (k) {
        var option = document.createElement("option");
        option.value = k[0]; option.textContent = k[1];
        kind.appendChild(option);
      });
      if (name.source === "author") kind.value = "business";
      li.appendChild(kind);
      var made = button("New identity", "new");
      made.addEventListener("click", function () { decide(name, "identities.new", { found: name.id, kind: kind.value }); });
      li.appendChild(made);
      var tag = button("Just a tag", "tag");
      tag.addEventListener("click", function () { decide(name, "identities.tag", { found: name.id }); });
      li.appendChild(tag);
      return li;
    }
    function draw() {
      list.textContent = "";
      state.names.forEach(function (name) { list.appendChild(row(name)); });
      var waiting = state.names.filter(function (n) { return n.status === "pending"; }).length;
      if (count) count.textContent = waiting.toLocaleString() + (waiting === 1 ? " name waits." : " names wait.");
    }
    function load() {
      var params = state.source ? { source: state.source } : {};
      return Caixa.rpc("identities.names", params).then(function (result) {
        state.names = result.names || [];
        draw();
      }, function (error) { problem(error.message); });
    }
    Array.prototype.forEach.call(root.querySelectorAll(".names-tabs [data-source]"), function (tab) {
      tab.addEventListener("click", function () {
        state.source = tab.getAttribute("data-source") || "";
        Array.prototype.forEach.call(root.querySelectorAll(".names-tabs [data-source]"), function (other) {
          other.setAttribute("aria-pressed", String(other === tab));
        });
        load();
      });
    });
    workbar();
    root.__namesToMatch = { ready: load(), state: state, load: load };
    return root.__namesToMatch;
  };
  function namesPage(allowed) {
    var root = document.querySelector(".names-to-match");
    if (!root) return;
    (allowed || Promise.resolve(true)).then(function (ok) { if (!ok || !Caixa.namesToMatch(root)) drawnTabs(root); });
  }
  function drawnTabs(root) {
    var tabs = root.querySelectorAll(".names-tabs [data-source]");
    Array.prototype.forEach.call(tabs, function (tab) {  // from disk: the tabs filter the names drawn
      tab.addEventListener("click", function () {
        var source = tab.getAttribute("data-source") || "";
        Array.prototype.forEach.call(tabs, function (other) { other.setAttribute("aria-pressed", String(other === tab)); });
        Array.prototype.forEach.call(root.querySelectorAll(".names-drawn [data-source]"), function (li) {
          li.hidden = Boolean(source) && li.getAttribute("data-source") !== source;
        });
      });
    });
  }

  var FOUND = [["identity", "Identities"], ["group", "Group Texts"], ["document", "Documents"], ["tag", "Tags"]];
  var SHOWN = 8;
  function letterOf(word) {
    var c = fold(word).charAt(0);
    if (c >= "a" && c <= "z") return c;
    return /[0-9]/.test(c) ? "0" : "_";
  }
  function marked(text) {  // a snippet, its matches between [ and ]
    var span = document.createElement("small");
    String(text || "").split(/(\[[^\]]*\])/).forEach(function (part) {
      if (/^\[.*\]$/.test(part)) {
        var mark = document.createElement("mark");
        mark.textContent = part.slice(1, -1);
        span.appendChild(mark);
      } else span.appendChild(document.createTextNode(part));
    });
    return span;
  }
  Caixa.find = function (form) {
    if (form.__find) return form.__find;
    form.hidden = false;
    var input = form.querySelector(".find-input"), results = form.querySelector(".find-results");
    var home = form.getAttribute("data-home") || "index.html";
    var base = home.slice(0, Math.max(0, home.length - "index.html".length));
    var manifest = null, letters = {}, asked = 0;
    function pieces() {
      if (!manifest) manifest = Caixa.load("find", [base + ".data/find-1.js"]).then(function (rows) {
        var found = {};
        rows.forEach(function (row) { found[row.l] = row.p; });
        return found;
      });
      return manifest;
    }
    function rowsFor(letter) {
      if (!letters[letter]) letters[letter] = pieces().then(function (found) {
        var hrefs = (found[letter] || []).map(function (href) { return base + href; });
        return hrefs.length ? Caixa.load("find-" + letter, hrefs) : [];
      });
      return letters[letter];
    }
    function matches(row, words) {
      var have = [row.n].concat(row.a || []).join(" ").split(/\s+/).map(fold);
      return words.every(function (word) { return have.some(function (h) { return h.indexOf(word) === 0; }); });
    }
    function group(label, items) {
      var section = document.createElement("section");
      section.className = "find-group";
      var heading = document.createElement("h3");
      heading.textContent = label;
      var list = document.createElement("ul");
      items.slice(0, SHOWN).forEach(function (item) {
        var li = document.createElement("li");
        var link = document.createElement("a");
        link.href = item.href; link.textContent = item.label;
        li.appendChild(link);
        if (item.under) li.appendChild(item.under);
        list.appendChild(li);
      });
      if (items.length > SHOWN) {
        var more = document.createElement("li");
        more.textContent = "and " + (items.length - SHOWN).toLocaleString() + " more";
        list.appendChild(more);
      }
      section.appendChild(heading); section.appendChild(list);
      return section;
    }
    function under(text) {
      if (!text) return null;
      var small = document.createElement("small");
      small.textContent = text;
      return small;
    }
    function show(found, inside) {
      results.textContent = "";
      FOUND.forEach(function (kind) {
        var items = found.filter(function (row) { return row.k === kind[0]; })
          .map(function (row) { return { label: row.n, href: base + row.h, under: under(row.s) }; });
        if (items.length) results.appendChild(group(kind[1], items));
      });
      if (inside && inside.length) {
        results.appendChild(group("Inside documents", inside.map(function (hit) {
          return { label: (hit.title || hit.original_filename) + ", page " + hit.page,
                   href: base + encodeURI(hit.file_path || "") + "#page=" + hit.page, under: marked(hit.snippet) };
        })));
      }
      if (!results.childNodes.length) {
        var none = document.createElement("p");
        none.className = "find-none";
        none.textContent = "Nothing is called that.";
        results.appendChild(none);
      }
      results.hidden = false;
    }
    function run() {
      var text = input.value.trim();
      var n = ++asked;
      if (!text) { results.hidden = true; results.textContent = ""; return Promise.resolve(null); }
      var words = fold(text).split(/\s+/).filter(Boolean);
      var local = rowsFor(letterOf(words[0])).then(function (rows) {
        return rows.filter(function (row) { return matches(row, words); });
      });
      var inside = Caixa.served()
        ? Caixa.rpc("documents.search", { query: text, limit: 10 }).then(function (r) { return r.hits || []; }, function () { return []; })
        : Promise.resolve(null);
      return Promise.all([local, inside]).then(function (both) {
        if (n !== asked) return null;  // a later question was asked meanwhile
        show(both[0], both[1]);
        return both;
      });
    }
    input.addEventListener("input", function () { run(); });
    input.addEventListener("keydown", function (event) { if (event.key === "Escape") { input.value = ""; run(); } });
    form.addEventListener("submit", function (event) { event.preventDefault(); run(); });
    form.__find = { run: run };
    return form.__find;
  };
  function findBox() {
    var form = document.querySelector(".shell-find");
    if (form) Caixa.find(form);
  }

  function identitiesPage(allowed) {
    var root = document.querySelector(".identities[data-pieces]");
    if (!root) return;
    var pieces = JSON.parse(root.getAttribute("data-pieces") || "[]");
    if (!pieces.length) return;
    Caixa.load("identities", pieces).then(function (rows) {
      var view = Caixa.identities(root, rows);
      (allowed || Promise.resolve(true)).then(function (ok) { if (ok) Caixa.authoring(view, root); });
    });
  }

  function identityPage(allowed) {
    var root = document.querySelector(".identity[data-identity]");
    if (!root) return;
    Caixa.identityPage(root);
    (allowed || Promise.resolve(true)).then(function (ok) { if (ok) Caixa.identityTools(root); });
  }

  function ready() {
    // What changes things waits until the box is known to take changes (box.status): with no
    // answer, or read-only, no tool shows (and Caixa itself refuses what it cannot take).
    var allowed = !Caixa.served() ? Promise.resolve(false)
      : Promise.resolve().then(function () { return Caixa.rpc("box.status", {}); }).then(function (status) {
        if (window.Caixa !== Caixa) return false;  // (a newer page's script took over meanwhile)
        Caixa.writable = !(status && status.read_only);
        if (!Caixa.writable) document.body.classList.add("caixa-read-only");
        return Caixa.canChange();
      }, function () { return false; });
    Caixa.allowed = allowed;
    mark(); targets(); findBox(); mailPage(); identitiesPage(allowed); identityPage(allowed); namesPage(allowed);
    return allowed.then(function (ok) {
      if (!ok) return;
      Caixa.reveal();
      if (document.querySelector(".workbar")) Caixa.working();
    });
  }
  Caixa.ready = ready;  // (for a page whose parts arrive later, and the tests)
  window.addEventListener("hashchange", mark);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", ready);
  else ready();
})();
