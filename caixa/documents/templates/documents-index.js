/* The documents' index: the groups (All, Matched, Unrecognized, Unassigned), the tags (any of them, or
   all), the years (five at a time, the chevrons opening the earlier and the later ones; more than one
   may be chosen) and the words typed keep the authors that match, each author's count and link
   following the years chosen, and the heat map shows only those years.
   Opened in Caixa (under /box/), the search form searches every page's words through Caixa
   (documents.search), for the year chosen, and lists the pages found, each opening at its page;
   the Ask box asks the documents (documents.ask) and shows the model's answer, marked as a model's,
   with the passages it cites, each opening its PDF at its page. Without this script everything
   shows. */
(function () {
  var controls = document.querySelector(".controls"), filters = document.querySelector(".filters");
  if (!controls || !filters) return;
  controls.hidden = false;
  filters.hidden = false;
  var filter = controls.querySelector(".doc-filter");
  var strip = filters.querySelector(".strip");
  var tiles = Array.prototype.slice.call(document.querySelectorAll(".authors .tile"));
  var headline = document.querySelector(".authors .headline"), none = document.querySelector(".authors .none");
  var chosenBox = document.querySelector(".chosen");
  var years = JSON.parse(strip.getAttribute("data-years") || "[]");
  var size = parseInt(strip.getAttribute("data-window"), 10) || 5;
  var state = { group: "all", tags: [], mode: "or", years: [], start: Math.max(0, years.length - size), pop: "" };
  var heat = document.querySelector(".heatgrid"), heatYears = document.querySelector(".heatyears");
  function plain(text) { return (text || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase(); }
  function make(tag, className, text) {
    var made = document.createElement(tag);
    if (className) made.className = className;
    if (text !== undefined) made.textContent = text;
    return made;
  }
  function chevron(direction) {
    var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("width", "12"); svg.setAttribute("height", "12"); svg.setAttribute("viewBox", "0 0 10 10");
    svg.setAttribute("aria-hidden", "true");
    var path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", direction === "left" ? "M7 1.5 3 5 7 8.5" : "M3 1.5 7 5 3 8.5");
    path.setAttribute("fill", "none"); path.setAttribute("stroke", "currentColor");
    path.setAttribute("stroke-width", "1.6"); path.setAttribute("stroke-linecap", "round"); path.setAttribute("stroke-linejoin", "round");
    svg.appendChild(path);
    return svg;
  }
  function apply() {
    var words = plain(filter.value).split(/\s+/).filter(Boolean);
    var shown = 0;
    tiles.forEach(function (tile) {
      var counts = JSON.parse(tile.getAttribute("data-counts") || "{}");
      var mine = (tile.getAttribute("data-tags") || "").split("|").filter(Boolean);
      var text = tile.getAttribute("data-words") || "";
      var ok = (state.group === "all" || tile.getAttribute("data-group") === state.group) &&
        (!state.years.length || state.years.some(function (y) { return counts[y]; })) &&
        words.every(function (word) { return text.indexOf(word) >= 0; });
      if (ok && state.tags.length) {
        var hits = state.tags.filter(function (t) { return mine.indexOf(t) >= 0; }).length;
        ok = state.mode === "and" ? hits === state.tags.length : hits > 0;
      }
      tile.hidden = !ok;
      if (!ok) return;
      shown += 1;
      var total = 0;
      Object.keys(counts).forEach(function (y) { if (!state.years.length || state.years.indexOf(y) >= 0) total += counts[y]; });
      var n = tile.querySelector(".n");
      n.textContent = total.toLocaleString();
      n.parentNode.lastChild.textContent = total === 1 ? " document" : " documents";
      var hrefs = JSON.parse(tile.getAttribute("data-hrefs") || "{}");
      var mine = state.years.filter(function (y) { return hrefs[y]; });
      if (mine.length) tile.setAttribute("href", hrefs[mine[mine.length - 1]]);  // (the latest year chosen that it has)
    });
    headline.textContent = (state.years.length ? state.years.slice().sort().join(", ") : "Every year") + " \u00b7 " + shown.toLocaleString() + " author" + (shown === 1 ? "" : "s");
    heatMap();
    none.hidden = shown !== 0;
    chosen();
  }
  // the heat map follows the years chosen (only their columns), and shows every year again with none
  function heatMap() {
    if (!heat) return;
    var cells = heat.querySelectorAll(".c"), labels = heatYears.querySelectorAll("span");
    var shownYears = [];
    Array.prototype.forEach.call(labels, function (label) {
      var year = label.getAttribute("data-year");
      var on = !state.years.length || state.years.indexOf(year) >= 0;
      label.hidden = !on;
      if (on) shownYears.push(year);
    });
    Array.prototype.forEach.call(cells, function (cell) { cell.hidden = !(!state.years.length || state.years.indexOf(cell.getAttribute("data-year")) >= 0); });
    var columns = "repeat(" + Math.max(1, shownYears.length) + ", minmax(0, 1fr))";
    heat.style.gridTemplateColumns = columns;
    heatYears.style.gridTemplateColumns = columns;
    // every other year is named (the even ones), each under its own column
    Array.prototype.forEach.call(labels, function (label) {
      var year = Number(label.getAttribute("data-year"));
      label.textContent = year % 2 === 0 || shownYears.length <= 3 ? String(year) : "";  // (a few years are all named)
    });
  }
  function chosen() {
    chosenBox.textContent = "";
    chosenBox.hidden = !state.tags.length && !state.years.length;
    if (!state.tags.length && !state.years.length) return;
    state.years.slice().sort().forEach(function (year) {
      var chip = make("button", "pill", year + " \u00d7");
      chip.type = "button";
      chip.setAttribute("aria-label", "Remove year " + year);
      chip.addEventListener("click", function () { pick(year); });
      chosenBox.appendChild(chip);
    });
    if (!state.tags.length) return;
    chosenBox.appendChild(document.createTextNode("Tagged " + (state.mode === "and" ? "with all of" : "with any of") + " "));
    state.tags.forEach(function (tag) {
      var chip = make("button", "pill", tag + " \u00d7");
      chip.type = "button";
      chip.setAttribute("aria-label", "Remove tag " + tag);
      chip.addEventListener("click", function () { toggleTag(tag); });
      chosenBox.appendChild(chip);
    });
  }
  // --- groups ---
  Array.prototype.forEach.call(filters.querySelectorAll("[data-group]"), function (button) {
    button.addEventListener("click", function () {
      state.group = button.getAttribute("data-group");
      Array.prototype.forEach.call(filters.querySelectorAll("[data-group]"), function (b) {
        b.setAttribute("aria-pressed", b === button ? "true" : "false");
      });
      apply();
    });
  });
  // --- tags ---
  var tagsButton = filters.querySelector(".tags-button"), tagsPop = filters.querySelector(".tags-pop");
  function toggleTag(tag) {
    var at = state.tags.indexOf(tag);
    if (tag) { if (at >= 0) state.tags.splice(at, 1); else state.tags.push(tag); }
    Array.prototype.forEach.call(filters.querySelectorAll(".tag-choice"), function (b) {
      b.setAttribute("aria-pressed", state.tags.indexOf(b.getAttribute("data-tag")) >= 0 ? "true" : "false");
    });
    if (tagsButton) tagsButton.setAttribute("aria-pressed", state.tags.length ? "true" : "false");
    apply();
  }
  function mode(which) {
    state.mode = which;
    filters.querySelector(".mode-switch").setAttribute("aria-checked", which === "and" ? "true" : "false");
    filters.querySelector(".m-or").setAttribute("data-on", which === "or" ? "true" : "false");
    filters.querySelector(".m-and").setAttribute("data-on", which === "and" ? "true" : "false");
    apply();
  }
  function popup(which) {
    state.pop = state.pop === which ? "" : which;
    if (tagsPop) { tagsPop.hidden = state.pop !== "tags"; tagsButton.setAttribute("aria-expanded", state.pop === "tags" ? "true" : "false"); }
    years_();
  }
  if (tagsButton) {
    tagsButton.addEventListener("click", function () { popup("tags"); });
    Array.prototype.forEach.call(filters.querySelectorAll(".tag-choice"), function (b) {
      b.addEventListener("click", function () { toggleTag(b.getAttribute("data-tag")); });
    });
    filters.querySelector(".mode-switch").addEventListener("click", function () { mode(state.mode === "or" ? "and" : "or"); });
    filters.querySelector(".m-or").addEventListener("click", function () { mode("or"); });
    filters.querySelector(".m-and").addEventListener("click", function () { mode("and"); });
    filters.querySelector(".tags-clear").addEventListener("click", function () { state.tags = []; toggleTag(""); });
  }
  // --- years: five at a time; the chevrons open the years before and after them ---
  // a year chosen is added to those chosen (or taken away); "" lets every year back
  function pick(year, start) {
    if (year === "") state.years = [];
    else { var at = state.years.indexOf(year); if (at >= 0) state.years.splice(at, 1); else state.years.push(year); }
    if (start !== undefined) state.start = Math.max(0, Math.min(start, Math.max(0, years.length - size)));
    state.pop = ""; if (tagsPop) tagsPop.hidden = true; years_(); apply();
  }
  function years_() {
    strip.textContent = "";
    if (!years.length) return;
    var first = state.start, last = Math.min(years.length, state.start + size) - 1;
    var left = make("button", "chv"); left.type = "button"; left.setAttribute("aria-label", "Earlier years");
    left.setAttribute("aria-haspopup", "true"); left.appendChild(chevron("left")); left.disabled = first === 0;
    left.addEventListener("click", function () { state.pop = state.pop === "left" ? "" : "left"; if (tagsPop) tagsPop.hidden = true; years_(); });
    strip.appendChild(left);
    years.slice(first, last + 1).forEach(function (year) {
      var button = make("button", "yr", year); button.type = "button";
      button.setAttribute("aria-pressed", state.years.indexOf(year) >= 0 ? "true" : "false");
      button.addEventListener("click", function () { pick(year); });
      strip.appendChild(button);
    });
    var right = make("button", "chv"); right.type = "button"; right.setAttribute("aria-label", "Later years");
    right.setAttribute("aria-haspopup", "true"); right.appendChild(chevron("right")); right.disabled = last >= years.length - 1;
    right.addEventListener("click", function () { state.pop = state.pop === "right" ? "" : "right"; if (tagsPop) tagsPop.hidden = true; years_(); });
    strip.appendChild(right);
    var all = make("button", "pill", "All years"); all.type = "button";
    all.setAttribute("aria-pressed", state.years.length === 0 ? "true" : "false");
    all.addEventListener("click", function () { pick(""); });
    strip.appendChild(all);
    if (state.pop === "left" || state.pop === "right") {
      var before = state.pop === "left";
      var list = before ? years.slice(0, first) : years.slice(last + 1);
      var pop = make("div", "pop");
      pop.style.cssText = "top:2.8rem;" + (before ? "right:" + (strip.offsetWidth - left.offsetLeft - left.offsetWidth - 60) + "px" : "right:0") + ";min-width:16rem";
      pop.setAttribute("role", "dialog");
      pop.appendChild(make("div", "k", (before ? "Before " + years[first] : "After " + years[last])));
      var grid = make("div", "years-grid"); grid.style.marginTop = ".5rem";
      list.forEach(function (year) {
        var button = make("button", "yr", year); button.type = "button";
        button.addEventListener("click", function () {
          var at = years.indexOf(year);
          pick(year, before ? at : at - size + 1);
        });
        grid.appendChild(button);
      });
      pop.appendChild(grid);
      strip.appendChild(pop);
    }
  }
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && state.pop) { state.pop = ""; if (tagsPop) tagsPop.hidden = true; if (tagsButton) tagsButton.setAttribute("aria-expanded", "false"); years_(); }
  });
  document.addEventListener("click", function (event) {
    if (state.pop && !event.target.closest(".pop, .tags-button, .chv")) {
      state.pop = "";
      if (tagsPop) tagsPop.hidden = true;
      if (tagsButton) tagsButton.setAttribute("aria-expanded", "false");
      years_();
    }
  });
  filter.addEventListener("input", apply);
  years_();
  apply();

  var form = document.querySelector("form.search"), hits = document.querySelector("ol.hits");
  var CAIXA = /^https?:$/.test(location.protocol) && location.pathname.indexOf("/box/") === 0;
  if (!form || !hits || !CAIXA) return;
  form.hidden = false;
  var here = "Documents/PDF/";
  function link(path) { return encodeURI(path.indexOf(here) === 0 ? path.slice(here.length) : "../../" + path); }
  function say(text) {
    hits.textContent = "";
    var item = document.createElement("li");
    item.className = "said";
    item.textContent = text;
    hits.appendChild(item);
  }
  function marked(parent, snippet) {  // [word] becomes <mark>word</mark>, everything else is text
    String(snippet || "").split(/(\[[^\]]*\])/).forEach(function (part) {
      if (/^\[[^\]]*\]$/.test(part)) {
        var mark = document.createElement("mark");
        mark.textContent = part.slice(1, -1);
        parent.appendChild(mark);
      } else if (part) parent.appendChild(document.createTextNode(part));
    });
  }
  function show(found) {
    hits.textContent = "";
    if (!found.length) { say("Nothing found."); return; }
    found.forEach(function (hit) {
      var item = document.createElement("li");
      var title = hit.title || hit.original_filename;
      var head = document.createElement("div");
      var name = document.createElement("strong");
      name.textContent = title;
      head.appendChild(name);
      var where = document.createElement("span");
      where.className = "where";
      where.textContent = " · " + [hit.author, hit.date, "page " + hit.page + (hit.source === "ocr" ? " (read by OCR)" : "")]
        .filter(Boolean).join(" · ");
      head.appendChild(where);
      item.appendChild(head);
      var snippet = document.createElement("p");
      snippet.className = "snippet";
      marked(snippet, hit.snippet);
      item.appendChild(snippet);
      var open = document.createElement("a");
      open.className = "open-document";
      open.href = link(hit.file_path) + "#page=" + hit.page;
      open.setAttribute("data-title", title);
      open.textContent = "Open at page " + hit.page;
      item.appendChild(open);
      hits.appendChild(item);
    });
  }
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    var params = { query: form.querySelector(".doc-search").value, limit: 50 };
    var kind = form.querySelector(".doc-type").value;
    if (kind) params.type = kind;
    if (state.years.length) { var chosenYears = state.years.slice().sort(); params.date_from = chosenYears[0]; params.date_to = chosenYears[chosenYears.length - 1]; }
    if (!params.query.trim() && !kind && !state.years.length) { hits.textContent = ""; return; }
    say("Searching…");
    fetch("/api/caixa/rpc", { method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" },
      body: JSON.stringify({ method: "documents.search", params: params }) })
      .then(function (response) { return response.json(); })
      .then(function (reply) {
        if (!reply.ok) throw new Error((reply.error && reply.error.message) || "Caixa refused.");
        show(reply.result.hits);
      })
      .catch(function (error) { say("The search could not be done: " + error.message); });
  });

  var ask = document.querySelector("form.ask"), answer = document.querySelector("section.answer");
  if (!ask || !answer) return;
  ask.hidden = false;
  function add(parent, tag, kind, text) {
    var made = document.createElement(tag);
    if (kind) made.className = kind;
    if (text !== undefined) made.textContent = text;
    parent.appendChild(made);
    return made;
  }
  function tell(text, kind) {
    answer.hidden = false;
    answer.textContent = "";
    add(answer, "p", kind || "said", text);
  }
  function cites(parent, text) {  // [n] becomes a link to its passage, everything else is text
    String(text || "").split(/(\[\d+\])/).forEach(function (part) {
      var number = /^\[(\d+)\]$/.exec(part);
      if (number) {
        var link = add(parent, "a", "cite", part);
        link.href = "#cite-" + number[1];
      } else if (part) parent.appendChild(document.createTextNode(part));
    });
  }
  function answered(reply) {
    if (reply.reason || reply.refused) { tell(reply.message, "refused"); return; }
    if (!reply.answer) { tell(reply.message || "Nothing was found."); return; }
    answer.hidden = false;
    answer.textContent = "";
    cites(add(answer, "p", "text"), reply.answer);
    add(answer, "p", "by", "Written by a model (" + reply.written_by.model + ") from " + reply.passages +
      " passages; check it against the pages it cites.");
    var list = add(answer, "ol", "cited");
    reply.citations.forEach(function (cited) {
      var item = add(list, "li");
      item.id = "cite-" + cited.n;
      var title = cited.title || cited.original_filename;
      add(item, "strong", "", "[" + cited.n + "] " + title);
      add(item, "span", "where", " · " + [cited.author, cited.date, "page " + cited.page +
        (cited.source === "ocr" ? " (read by OCR)" : "")].filter(Boolean).join(" · "));
      add(item, "blockquote", "", cited.passage);
      var open = add(item, "a", "open-document", "Open at page " + cited.page);
      open.href = link(cited.file_path) + "#page=" + cited.page;
      open.setAttribute("data-title", title);
    });
  }
  ask.addEventListener("submit", function (event) {
    event.preventDefault();
    var question = ask.querySelector(".doc-ask").value.trim();
    if (!question) { answer.hidden = true; return; }
    tell("Asking… (a model on this computer reads the pages found)");
    fetch("/api/caixa/rpc", { method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" },
      body: JSON.stringify({ method: "documents.ask", params: { question: question } }) })
      .then(function (response) { return response.json(); })
      .then(function (reply) {
        if (!reply.ok) throw new Error((reply.error && reply.error.message) || "Caixa refused.");
        answered(reply.result);
      })
      .catch(function (error) { tell("The question could not be asked: " + error.message, "refused"); });
  });
})();
