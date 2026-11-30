/* The box's shell: the sidebar every page shares, a section's data loaded in pieces, and a list
   that keeps only the rows on screen in the page.

   - A view of a page (People/People.html#family) is marked as where you are when the address
     names it.
   - Caixa.load(key, hrefs) gives a list's rows, in the order of its pieces. From disk each piece is
     a script tag (browsers refuse to fetch local files), which calls Caixa.piece; served by caixa
     serve, each is fetched and its JSON read. A piece that cannot be read is named on the page,
     and the others' rows still come.
   - Caixa.list(container, rows, draw, rowHeight) draws only the rows on screen and a margin, at
     most 500, as the container scrolls. */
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
