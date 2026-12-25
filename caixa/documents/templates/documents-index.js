/* The documents' index: every document is a row. The category buttons (All, Family, Friends, Business,
   Acquaintances, Unassigned, Unrecognized), the tags (any of them, or all), the years (five at a time,
   the chevrons opening the earlier and the later ones; more than one may be chosen) and the words typed
   keep the rows that match, each button's count following the other filters, and the heat map shows
   only the years chosen. The page carries its first screen of rows; the rest are data beside it
   (`.data/documents-<n>.js`): from disk each piece is a script tag, served each is fetched. Every row is
   held in memory and only those near the screen are on the page, a spacer standing for the others.
   Opened in Caixa (under /box/), the search form searches every page's words through Caixa
   (documents.search), for the year chosen, and lists the pages found, each opening at its page;
   the Ask box asks the documents (documents.ask) and shows the model's answer, marked as a model's,
   with the passages it cites, each opening its PDF at its page. Without this script every row it
   carries shows, and every link works. */
(function () {
  var controls = document.querySelector(".controls"), filters = document.querySelector(".filters");
  var list = document.querySelector("ol.drows");
  if (!controls || !filters || !list) return;
  controls.hidden = false;
  filters.hidden = false;
  var filter = controls.querySelector(".doc-filter");
  var strip = filters.querySelector(".strip");
  var headline = document.querySelector(".docs .headline"), none = document.querySelector(".docs .none");
  var chosenBox = document.querySelector(".chosen");
  var years = JSON.parse(strip.getAttribute("data-years") || "[]");
  var size = parseInt(strip.getAttribute("data-window"), 10) || 5;
  var state = { group: "all", tags: [], mode: "or", years: [], start: Math.max(0, years.length - size), pop: "", view: "list" };
  var heat = document.querySelector(".heatgrid"), heatYears = document.querySelector(".heatyears");
  var SERVED = /^https?:$/.test(location.protocol), PREFIX = "Caixa.piece(", MARGIN = 10;
  var Caixa = window.Caixa = window.Caixa || {}, waiting = Caixa.waiting = Caixa.waiting || {};
  if (!Caixa.piece) Caixa.piece = function (data) {
    var resolve = waiting[data.key + "#" + data.n];
    if (resolve) { delete waiting[data.key + "#" + data.n]; resolve(data); }
  };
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
  // --- the rows: the page's own, then the pieces' ---
  var rows = Array.prototype.slice.call(list.children).filter(function (el) { return el.classList.contains("drow"); });
  rows.forEach(function (el) { list.removeChild(el); });
  var shown = [];                                   // the rows that match, in order
  var above = make("li", "spacer"), below = make("li", "spacer");
  above.setAttribute("aria-hidden", "true"); below.setAttribute("aria-hidden", "true");
  var pitch = 0, from = -1, upto = -1, loading = false;
  var rowSearch = document.querySelector("form.rowsearch");
  var rsField = rowSearch && rowSearch.querySelector(".rs-field"), rsText = rowSearch && rowSearch.querySelector(".rs-text");
  var filterTimer = null;
  function scheduleApply(immediate) {
    clearTimeout(filterTimer);
    if (immediate) { apply(); return; }
    filterTimer = setTimeout(apply, 120);
  }
  if (rowSearch) {
    rowSearch.hidden = false;
    rowSearch.addEventListener("submit", function (event) { event.preventDefault(); scheduleApply(true); });
    rsField.addEventListener("change", function () { scheduleApply(true); });
    rsText.addEventListener("input", function () { scheduleApply(!rsText.value.trim()); });
  }
  // what a row is searched by (kept on the row, folded once): its identity (the author) or its title
  function authorOf(el) { if (el._author === undefined) el._author = plain(el.getAttribute("data-identity") || ""); return el._author; }
  function titleOf(el) {
    if (el._title === undefined) { var link = el.querySelector("a.open-document"); el._title = plain(link ? link.textContent : ""); }
    return el._title;
  }
  function text(el) { return el.getAttribute("data-words") || ""; }
  function wordsOf(el) {
    if (el._words === undefined) el._words = text(el) + " " + authorOf(el);
    return el._words;
  }
  function category(el) { return el.getAttribute("data-category") || "unassigned"; }
  function matches(el, ignoreGroup, typed, asked) {
    if (!ignoreGroup && state.group !== "all" && category(el) !== state.group) return false;
    if (state.years.length && state.years.indexOf(el.getAttribute("data-year")) < 0) return false;
    if (state.tags.length) {
      var mine = (el.getAttribute("data-tags") || "").split("|").filter(Boolean);
      var hits = state.tags.filter(function (t) { return mine.indexOf(t) >= 0; }).length;
      if (state.mode === "and" ? hits !== state.tags.length : hits === 0) return false;
    }
    if (typed.length) {
      var words = wordsOf(el);
      if (!typed.every(function (word) { return words.indexOf(word) >= 0; })) return false;
    }
    if (!asked.length) return true;
    var hay = rsField.value === "title" ? titleOf(el) : authorOf(el);
    return asked.every(function (word) { return hay.indexOf(word) >= 0; });
  }
  function measure() {
    if (pitch) return;
    var probe = rows[0];
    if (!probe) return;
    list.appendChild(probe);
    pitch = probe.getBoundingClientRect().height || 43;
    list.removeChild(probe);
  }
  // attach only the rows around the screen
  function place() {
    if (state.view === "people") return;
    if (!shown.length) { list.textContent = ""; from = upto = -1; return; }
    measure();
    var top = list.getBoundingClientRect().top + window.pageYOffset;
    var first = Math.max(0, Math.floor((window.pageYOffset - top) / pitch) - MARGIN);
    var last = Math.min(shown.length - 1, Math.ceil((window.pageYOffset + window.innerHeight - top) / pitch) + MARGIN);
    if (last < first) { first = Math.max(0, Math.min(first, shown.length - 1)); last = first; }
    if (first === from && last === upto) return;
    from = first; upto = last;
    above.style.height = (first * pitch) + "px";
    below.style.height = ((shown.length - 1 - last) * pitch) + "px";
    var fragment = document.createDocumentFragment();
    fragment.appendChild(above);
    for (var i = first; i <= last; i++) fragment.appendChild(shown[i]);
    fragment.appendChild(below);
    list.textContent = "";
    list.appendChild(fragment);
  }
  // --- the rows chosen to be corrected together (served, not read-only) ---
  var selbar = document.querySelector(".selbar"), pickAll = selbar && selbar.querySelector(".pick-all"), lastPicked = null;
  function isPicked(el) { return el.classList.contains("picked"); }
  function setPicked(el, on) {
    el.classList.toggle("picked", on);
    var box = el.querySelector("input.pick");
    if (box) box.checked = on;
  }
  function pickedRows() { return rows.filter(isPicked); }
  function selection() {
    if (!selbar) return;
    var n = pickedRows().length, all = shown.length > 0 && shown.every(isPicked);
    selbar.querySelector(".picked").textContent = n ? n.toLocaleString() + " selected" : "";
    selbar.querySelector(".shown").textContent = "(" + shown.length.toLocaleString() + ")";
    pickAll.checked = all;
    pickAll.indeterminate = !all && n > 0;
    Array.prototype.forEach.call(selbar.querySelectorAll(".ungroup-picked, .read-text-picked, .read-model-picked"), function (button) { button.hidden = !n; });
  }
  function apply() {
    var typed = plain(filter.value).split(/\s+/).filter(Boolean);
    var asked = rsText ? plain(rsText.value).split(/\s+/).filter(Boolean) : [];
    var counts = { all: 0 };
    shown = [];
    rows.forEach(function (el) {
      if (!matches(el, true, typed, asked)) return;
      counts.all += 1;
      var cat = category(el);
      counts[cat] = (counts[cat] || 0) + 1;
      if (state.group === "all" || cat === state.group) shown.push(el);
    });
    var inView = new Set(shown);
    rows.forEach(function (el) { if (isPicked(el) && !inView.has(el)) setPicked(el, false); });  // (only what is shown stays chosen)
    selection();
    Array.prototype.forEach.call(filters.querySelectorAll("[data-group]"), function (button) {
      var n = button.querySelector(".cnt");
      if (n) n.textContent = (counts[button.getAttribute("data-group")] || 0).toLocaleString();
    });
    var who = "";
    if (state.view === "people") {
      var seen = new Set();
      shown.forEach(function (el) { seen.add(el.getAttribute("data-identity")); });
      who = " in " + seen.size.toLocaleString() + (seen.size === 1 ? " identity" : " identities");
    }
    headline.textContent = (state.years.length ? state.years.slice().sort().join(", ") : "Every year") + " \u00b7 " + shown.length.toLocaleString() + " document" + (shown.length === 1 ? "" : "s") + who + (loading ? " (reading the rest\u2026)" : "");
    heatMap();
    none.hidden = shown.length !== 0 || loading;
    chosen();
    from = upto = -1;
    if (state.view === "people") drawPeople();
    else place();  // (last: the chips and the heat map above may have moved the list)
  }
  var scheduled = false;
  function soon() { if (!scheduled) { scheduled = true; window.requestAnimationFrame(function () { scheduled = false; place(); }); } }
  window.addEventListener("scroll", soon, { passive: true });
  window.addEventListener("resize", soon);
  // the pieces: from disk a script tag each, served a fetch each; one that cannot be read is named
  function readPiece(body) {
    if (body.slice(0, PREFIX.length) !== PREFIX) throw new Error("not a piece");
    return JSON.parse(body.slice(PREFIX.length, body.lastIndexOf(")")));
  }
  function onePiece(href, n) {
    if (SERVED) {
      return fetch(href, { credentials: "same-origin", cache: "no-store" }).then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.text();
      }).then(readPiece);
    }
    return new Promise(function (resolve, reject) {
      waiting["documents#" + n] = resolve;
      var script = document.createElement("script");
      script.src = href;
      script.onerror = function () { delete waiting["documents#" + n]; reject(new Error("missing")); };
      document.head.appendChild(script);
    });
  }
  function problem(href) {
    var note = document.querySelector(".piece-problem");
    if (!note) {
      note = make("p", "piece-problem", "Part of this list could not be read:");
      note.setAttribute("role", "alert");
      list.parentNode.insertBefore(note, list);
    }
    note.textContent += " " + href.split("/").pop();
  }
  var hrefs = [];
  try { hrefs = JSON.parse(list.getAttribute("data-pieces") || "[]"); } catch (e) { hrefs = []; }
  if (hrefs.length) {
    loading = true;
    Promise.all(hrefs.map(function (href, index) {
      return onePiece(href, index + 1).then(function (data) { return data.rows || []; }, function () { problem(href); return []; });
    })).then(function (parts) {
      var holder = document.createElement("template");
      holder.innerHTML = [].concat.apply([], parts).join("");
      rows = rows.concat(Array.prototype.slice.call(holder.content.children));
      loading = false;
      apply();
    });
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
  filter.addEventListener("input", function () { scheduleApply(!filter.value.trim()); });
  years_();
  apply();

  // --- People: the same documents, grouped by the identity each belongs to ---
  // An identity's tile shows its documents' count and where it is sorted. Served, a tile's field corrects
  // whose they are (an identity known, or a new name that makes one) and a tile dropped on another merges them;
  // what is done shows at once, and the pages show it after Update the pages.
  var peopleBox = document.querySelector(".people");
  var FACES = JSON.parse(peopleBox && peopleBox.getAttribute("data-faces") || "{}");  // (a picture for whoever has one)
  var viewSwitch = rowSearch && rowSearch.querySelector(".view-switch");
  var TILES = 120, tileLimit = TILES, dragging = "", knownNames = [];
  var LOOSE = "Unrecognized";
  function canEdit() { return SERVED && location.pathname.indexOf("/box/") === 0 && !/(?:^|;\s*)caixa-mode=read-only(?:;|$)/.test(document.cookie); }
  function itemOf(el) { return el.getAttribute("data-item"); }
  function identityOf(el) { return el.getAttribute("data-identity") || LOOSE; }
  function profileOf(el) { return { category: el.getAttribute("data-category") || "", matched: !!el.getAttribute("data-matched"), path: (el.querySelector(".path") || {}).textContent || "" }; }
  var NEW = { category: "", matched: true, path: "Unassigned" }, NOBODY = { category: "unrecognized", matched: false, path: LOOSE };
  function firstOf(name) { var key = plain(name); return rows.filter(function (el) { return plain(identityOf(el)) === key; })[0]; }
  // rows now belong to `name` (what the page will say after the next update, said now)
  function recast(group, name, profile) {
    group.forEach(function (el) {
      el.setAttribute("data-identity", name); el.setAttribute("data-category", profile.category); el.setAttribute("data-matched", profile.matched ? "1" : "");
      el._author = undefined; el._words = undefined;
      var dot = el.querySelector(".cdot"); if (dot) dot.className = "cdot c-" + (profile.category || "unassigned");
      var link = el.querySelector(".identity"); if (link) link.parentNode.replaceChild(make("span", "identity", name), link);
      var path = el.querySelector(".path"); if (path) path.textContent = profile.path;
    });
  }
  function initials(name) {
    var words = name.replace(/[^\p{L}\p{N}]+/gu, " ").split(" ").filter(Boolean);
    if (!words.length) return "?";
    return (words[0].charAt(0) + (words.length > 1 ? words[words.length - 1].charAt(0) : words[0].charAt(1))).toUpperCase();
  }
  function groups() {
    var by = Object.create(null), order = [];
    shown.forEach(function (el) {
      var name = identityOf(el), one = by[name];
      if (!one) { one = by[name] = Object.assign({ name: name, rows: [] }, profileOf(el)); one.category = category(el); order.push(one); }
      one.rows.push(el);
    });
    order.sort(function (a, b) {
      if (a.name === LOOSE) return 1;
      if (b.name === LOOSE) return -1;
      return a.name.localeCompare(b.name, undefined, { sensitivity: "base" });
    });
    return order;
  }
  function openList(name) {  // a tile's face: its documents, as the list
    var all = filters.querySelector('[data-group="all"]');
    state.group = "all";
    Array.prototype.forEach.call(filters.querySelectorAll("[data-group]"), function (b) { b.setAttribute("aria-pressed", b === all ? "true" : "false"); });
    rsField.value = "author"; rsText.value = name;
    setView("list");
  }
  function tile(group) {
    var loose = group.name === LOOSE, edit = canEdit() && !loose, n = group.rows.length;
    var box = make("div", "ptile"); box.setAttribute("data-name", group.name);
    var face = make("div", "pface c-" + (group.category || "unassigned"), initials(group.name));
    if (Object.prototype.hasOwnProperty.call(FACES, group.name)) {  // (over the initials, which stay where it is gone)
      var picture = make("img"); picture.alt = ""; picture.loading = "lazy"; picture.draggable = false;
      picture.addEventListener("error", function () { face.removeChild(picture); });
      picture.src = FACES[group.name];
      face.appendChild(picture);
    }
    face.setAttribute("role", "button"); face.tabIndex = 0; face.title = "Show the documents as a list";
    face.setAttribute("aria-label", "List the documents of " + group.name);
    face.addEventListener("click", function () { openList(group.name); });
    face.addEventListener("keydown", function (event) { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); openList(group.name); } });
    box.appendChild(face);
    box.appendChild(make("span", "pcount", n.toLocaleString() + " document" + (n === 1 ? "" : "s")));
    var field = make("input", "pname"); field.value = group.name; field.autocomplete = "off"; field.readOnly = !edit;
    field.setAttribute("aria-label", "Identity of the documents of " + group.name);
    if (edit) {
      field.setAttribute("list", "people-known");
      field.addEventListener("change", function () { retarget(group, field); });
      field.addEventListener("keydown", function (event) { if (event.key === "Escape") { field.value = group.name; field.blur(); } });
    }
    box.appendChild(field);
    box.appendChild(make("small", "ppath", loose ? "" : group.path));
    if (edit) {
      var out = make("button", "pungroup", "Ungroup"); out.type = "button";
      out.title = "They have no author after all: file them in Unrecognized";
      out.addEventListener("click", function () { ungroup(group.rows, group.name); });
      box.appendChild(out);
      face.draggable = true;
      face.addEventListener("dragstart", function (event) {
        dragging = group.name; box.classList.add("dragging");
        event.dataTransfer.setData("text/plain", group.name); event.dataTransfer.effectAllowed = "move";
      });
      face.addEventListener("dragend", function () { dragging = ""; box.classList.remove("dragging"); });
    }
    if (canEdit() && !loose) {
      box.addEventListener("dragover", function (event) { if (dragging && dragging !== group.name) { event.preventDefault(); box.classList.add("over"); } });
      box.addEventListener("dragleave", function () { box.classList.remove("over"); });
      box.addEventListener("drop", function (event) {
        event.preventDefault(); box.classList.remove("over");
        var from = dragging; dragging = "";
        if (from && from !== group.name) mergeInto(from, group.name);
      });
    }
    return box;
  }
  function drawPeople() {
    var all = groups(), fragment = document.createDocumentFragment();
    all.slice(0, tileLimit).forEach(function (one) { fragment.appendChild(tile(one)); });
    if (all.length > tileLimit) {
      var more = make("button", "people-more", "Show " + Math.min(TILES, all.length - tileLimit).toLocaleString() + " more of " + (all.length - tileLimit).toLocaleString()); more.type = "button";
      more.addEventListener("click", function () { tileLimit += TILES; drawPeople(); });
      fragment.appendChild(more);
    }
    peopleBox.textContent = "";
    peopleBox.appendChild(fragment);
  }
  function known() {  // the identities to look up (those of the rows, and, served, every one of the box)
    var names = {};
    rows.forEach(function (el) { if (el.getAttribute("data-matched")) names[identityOf(el)] = true; });
    var fill = function () {
      var holder = document.getElementById("people-known");
      if (!holder) { holder = make("datalist"); holder.id = "people-known"; document.body.appendChild(holder); }
      holder.textContent = "";
      Object.keys(names).sort(function (a, b) { return a.localeCompare(b, undefined, { sensitivity: "base" }); }).forEach(function (name) {
        var option = make("option"); option.value = name; holder.appendChild(option);
      });
    };
    fill();
    if (canEdit()) rpc("people.list", {}).then(function (told) { (told.people || []).forEach(function (one) { names[one.name] = true; }); fill(); }, function () {});
  }
  function setView(view) {
    state.view = view;
    var people = view === "people";
    if (viewSwitch) viewSwitch.setAttribute("aria-pressed", people ? "true" : "false");
    rowSearch.querySelector(".vm-list").setAttribute("data-on", people ? "false" : "true");
    rowSearch.querySelector(".vm-people").setAttribute("data-on", people ? "true" : "false");
    list.hidden = people; peopleBox.hidden = !people;
    if (selbar) selbar.hidden = people || !canEdit();
    tileLimit = TILES;
    if (people) known();
    apply();
  }
  if (viewSwitch) viewSwitch.addEventListener("click", function () { setView(state.view === "people" ? "list" : "people"); });
  function counted(n, what) { return n.toLocaleString() + " " + what + (n === 1 ? "" : "s"); }
  function mergeInto(from, into) {  // an identity dropped on another: all of its documents, whatever the filters
    var mine = rows.filter(function (el) { return identityOf(el) === from; }), target = firstOf(into);
    if (!mine.length || !target) return;
    var both = !!mine[0].getAttribute("data-matched") && !!target.getAttribute("data-matched");
    var asked = both ? rpc("people.join", { target: into, people: [from] })
      : rpc("documents.update.many", { item_ids: mine.map(itemOf), author: into });
    asked.then(function () {
      recast(mine, identityOf(target), target.getAttribute("data-matched") ? profileOf(target) : NEW);
      noteOnPage(from + " is now part of " + into + " (" + counted(mine.length, "document") + "). The pages show it at the next Update the pages.");
      apply();
    }, function (error) { noteOnPage(error.message); });
  }
  function retarget(group, field) {  // a tile's field: whose these documents are
    var typed = field.value.trim().replace(/\s+/g, " ");
    if (!typed || typed === group.name) { field.value = group.name; return; }
    if (plain(typed) === plain(LOOSE)) { field.value = group.name; noteOnPage("To make documents unrecognized, use Ungroup."); return; }
    var other = firstOf(typed), mine = group.rows;
    rpc("documents.update.many", { item_ids: mine.map(itemOf), author: typed }).then(function (result) {
      if (!result.updated) { noteOnPage((result.failed[0] && result.failed[0].error) || "No document could be changed."); field.value = group.name; return; }
      recast(mine, other ? identityOf(other) : typed, other && other.getAttribute("data-matched") ? profileOf(other) : NEW);
      known();
      noteOnPage(counted(result.updated, "document") + " now belong" + (result.updated === 1 ? "s" : "") + " to " + typed + (other ? "" : ", a new identity") + ". The pages show it at the next Update the pages.");
      apply();
    }, function (error) { noteOnPage(error.message); field.value = group.name; });
  }
  function ungroup(group, name) {
    rpc("documents.ungroup", { item_ids: group.map(itemOf) }).then(function (result) {
      recast(group, LOOSE, NOBODY);
      group.forEach(function (el) { setPicked(el, false); });
      noteOnPage(counted(result.ungrouped, "document") + " ungrouped" + (name ? " from " + name : "") + ": filed in Unrecognized, to correct one by one. The pages show it at the next Update the pages.");
      apply();
    }, function (error) { noteOnPage(error.message); });
  }
  if (selbar) {
    var looseButton = selbar.querySelector(".ungroup-picked");
    if (looseButton) looseButton.addEventListener("click", function () { ungroup(pickedRows(), ""); });
    // the rows chosen are read later, as a job: their text (OCR), or by a model on this computer
    var start = function (method, button, said) {
      if (!button) return;
      button.addEventListener("click", function () {
        var chosen = pickedRows().map(itemOf);
        if (!chosen.length) return;
        rpc(method, { item_ids: chosen }).then(function (job) {
          noteOnPage("Started job " + job.id + ": " + said(counted(chosen.length, "document")) + " The Jobs page in Caixa shows how it goes.");
        }, function (error) { noteOnPage(error.message); });
      });
    };
    start("documents.reprocess", selbar.querySelector(".read-text-picked"), function (n) { return "the text of " + n + " is being read (a searchable PDF replaces each file)."; });
    start("documents.enrich", selbar.querySelector(".read-model-picked"), function (n) { return "reading with the model, " + n + " (an organized document only gets a summary, a type and a category)."; });
  }

  var note = null, noteTimer = 0;
  function noteOnPage(text) {  // a note over the page that goes by itself: the form has closed
    if (!note) {
      note = make("div", "page-note"); note.setAttribute("role", "status");
      note.addEventListener("click", function () { note.classList.remove("on"); });
      document.body.appendChild(note);
    }
    note.textContent = text;
    note.classList.add("on");
    clearTimeout(noteTimer);
    noteTimer = setTimeout(function () { note.classList.remove("on"); }, 12000);
  }

  // --- Correct: served, and not read-only, a row's button opens the form for its document ---
  var WRITABLE = SERVED && location.pathname.indexOf("/box/") === 0 &&
    !/(?:^|;\s*)caixa-mode=read-only(?:;|$)/.test(document.cookie);
  function rpc(method, params) {
    return fetch("/api/caixa/rpc", { method: "POST", credentials: "same-origin", headers: { "content-type": "application/json" },
      body: JSON.stringify({ method: method, params: params || {} }) })
      .then(function (response) { return response.json(); })
      .then(function (reply) {
        if (!reply.ok) throw new Error((reply.error && reply.error.message) || "Caixa refused.");
        return reply.result;
      });
  }
  if (WRITABLE) {
    list.classList.add("can-correct");
    selbar.hidden = false;
    selection();
    pickAll.addEventListener("change", function () {
      shown.forEach(function (el) { setPicked(el, pickAll.checked); });
      lastPicked = null;
      selection();
    });
    list.addEventListener("click", function (event) {
      var box = event.target.closest ? event.target.closest("input.pick") : null;
      if (!box) return;
      var row = box.closest(".drow"), on = box.checked;
      if (event.shiftKey && lastPicked && shown.indexOf(lastPicked) >= 0 && shown.indexOf(row) >= 0) {  // a range, as in the index
        var a = shown.indexOf(lastPicked), b = shown.indexOf(row);
        shown.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(function (el) { setPicked(el, on); });
      } else setPicked(row, on);
      lastPicked = row;
      selection();
    });
    var dialog = null, counter = 0;
    var correcting = function (item, title, many) {  // `many`: the items of the rows chosen, or null for one
      if (!dialog) {
        dialog = make("dialog", "correct-dialog");
        dialog.innerHTML = '<form method="dialog"><h2></h2><p class="note" hidden></p>' +
          '<label>Author<input name="author" placeholder="A known identity, or a new name to make one" autocomplete="off"></label>' +
          '<label>Date<input name="date" placeholder="YYYY, YYYY-MM or YYYY-MM-DD" autocomplete="off"></label>' +
          '<label>Title<input name="title" autocomplete="off"></label>' +
          '<label>Type<select name="type"><option value="">as it is</option></select></label>' +
          '<div class="actions"><button type="submit" class="primary">Apply</button><button type="button" class="cancel">Cancel</button>' +
          '<span class="said" role="status"></span></div></form>';
        document.body.appendChild(dialog);
        dialog.querySelector(".cancel").addEventListener("click", function () { dialog.close(); });
        Array.prototype.forEach.call(dialog.querySelectorAll("input[name], select[name]"), function (field) {
          field.addEventListener("input", function () { field.setAttribute("data-typed", "1"); });
        });
        dialog.querySelector("form").addEventListener("submit", function (event) {
          event.preventDefault();
          var group = dialog._many, said = dialog.querySelector(".said");
          var params = group ? { item_ids: group } : { item_id: dialog.getAttribute("data-item") };
          var typed = 0;
          Array.prototype.forEach.call(dialog.querySelectorAll("[name]"), function (field) {
            // only what was changed in this edit is written: for one document, what differs from what it had; for
            // several, what was filled in (they have no one value to compare with)
            if (field.value.trim() && (group || field.value.trim() !== (field.getAttribute("data-was") || ""))) { params[field.name] = field.value.trim(); typed += 1; }
          });
          if (group && !typed) { said.textContent = "Fill in what is to change: the other fields stay as each document has them."; return; }
          said.textContent = "Filing\u2026";
          if (group) {
            rpc("documents.update.many", params).then(function (result) {
              if (!result.updated) { said.textContent = (result.failed[0] && result.failed[0].error) || "No document could be filed."; return; }
              dialog.close();
              // the rows chosen were corrected: they are no longer chosen (they show their new values after the update)
              rows.forEach(function (el) { setPicked(el, false); });
              selection();
              noteOnPage(result.updated.toLocaleString() + " document" + (result.updated === 1 ? "" : "s") + " will be shown as corrected at the next Update the pages." +
                (result.failed.length ? " " + result.failed.length.toLocaleString() + " could not be filed: " + result.failed[0].error : ""));
            }, function (error) { said.textContent = error.message; });
            return;
          }
          rpc("documents.update", params).then(function (result) {
            dialog.close();
            noteOnPage("1 document is filed as " + result.document.file_path + ". The pages show it at the next Update the pages.");
          }, function (error) { said.textContent = error.message; });
        });
      }
      dialog._many = many && many.length > 1 ? many : null;
      dialog.setAttribute("data-item", item);
      dialog.querySelector("h2").textContent = dialog._many ? "Correct " + dialog._many.length.toLocaleString() + " selected documents" : "Correct " + title;
      var note = dialog.querySelector(".note");
      note.hidden = !dialog._many;
      note.textContent = dialog._many ? "Fill in only what is to change in every one of them. The fields you leave empty stay as each document has them." : "";
      dialog.querySelector(".said").textContent = "";
      Array.prototype.forEach.call(dialog.querySelectorAll("datalist"), function (d) { d.parentNode.removeChild(d); });
      Array.prototype.forEach.call(dialog.querySelectorAll("input[name]"), function (input) { input.value = ""; input.removeAttribute("list"); input.removeAttribute("data-typed"); });
      var select = dialog.querySelector("select");
      while (select.options.length > 1) select.remove(1);
      select.removeAttribute("data-typed");
      dialog.showModal();
      rpc("documents.candidates", { item_id: item }).then(function (told) {
        Array.prototype.forEach.call(dialog.querySelectorAll("input[name]"), function (input) {
          var now = dialog._many ? "" : told.document[input.name] || "";  // (several: nothing is filled in)
          if (!input.getAttribute("data-typed")) input.value = now;  // (what the owner has already typed stays)
          input.setAttribute("data-was", now);
          var found = (told.candidates[input.name] || []).map(function (one) { return { value: one.value, label: "from " + one.label }; });
          if (input.name === "author") {  // (the identities already made come next: one chosen files the document under it)
            var seen = {};
            found.forEach(function (one) { seen[one.value] = true; });
            (told.identities || []).forEach(function (one) { if (!seen[one.value]) found.push({ value: one.value, label: "identity \u00B7 " + one.label }); });
          }
          if (!found.length) return;
          var options = make("datalist"); options.id = "known-" + (counter += 1);
          found.forEach(function (one) {
            var option = make("option"); option.value = one.value; option.label = one.label;
            options.appendChild(option);
          });
          dialog.querySelector("form").appendChild(options);
          input.setAttribute("list", options.id);
        });
        told.types.forEach(function (kind) {
          var option = make("option", "", kind.label); option.value = kind.value; select.appendChild(option);
        });
        var type = dialog._many ? "" : told.document.type || "";
        if (!select.getAttribute("data-typed")) select.value = type;
        select.setAttribute("data-was", type);
      }, function (error) { dialog.querySelector(".said").textContent = error.message; });
    };
    list.addEventListener("click", function (event) {
      var button = event.target.closest ? event.target.closest("button.correct") : null;
      if (!button) return;
      var row = button.closest(".drow");
      var chosen = isPicked(row) ? pickedRows().map(function (el) { return el.getAttribute("data-item"); }) : [];
      correcting(row.getAttribute("data-item"), (row.querySelector("a.open-document") || row).textContent, chosen.length > 1 ? chosen : null);
    });
  }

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
