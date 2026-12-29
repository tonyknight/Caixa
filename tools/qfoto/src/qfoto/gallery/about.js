// What is known about a photo, in plain words: `qfoto.about(photo, value)` turns its full metadata (a
// piece of `data/full/`) into sections of lines. A value the query knows says which query finds the
// photos that share it.
(function (root) {
  "use strict";
  const qfoto = (root.qfoto = root.qfoto || {});
  const DAYS = "Sunday Monday Tuesday Wednesday Thursday Friday Saturday".split(" ");
  const TURNED = { 1: "upright", 2: "stored mirrored", 3: "stored upside down", 4: "stored upside down and mirrored", 5: "stored on its side and mirrored", 6: "stored on its side", 7: "stored on its side and mirrored", 8: "stored on its side" };
  const KNOWN = { year: "only the year is known", month: "only the year and month are known", day: "the time is not known" };
  const FIELDS = {
    cx_date_taken: "date", cx_date_taken_utc_offset: "time zone", cx_caption: "caption", cx_headline: "headline", cx_event: "event", cx_source: "source",
    cx_camera_make: "camera", cx_camera_model: "camera", cx_camera_serial_number: "serial number", cx_lens_model: "lens", cx_software: "software",
    cx_aperture: "exposure", cx_exposure_seconds: "exposure", cx_iso: "exposure", cx_sublocation: "place", cx_city: "place", cx_state_province: "place",
    cx_country: "place", cx_country_code: "country code", cx_latitude: "position", cx_longitude: "position", cx_altitude_meters: "height",
    cx_gps_map_datum: "map datum", cx_gps_version: "GPS version", cx_orientation: "orientation",
  };

  /** `2023-07-04T18:30:05.12` as `Tuesday 4 July 2023, 18:30:05`; `1975` as `1975`. */
  function moment(text) {
    const [day, time] = text.split("T");
    const [y, m, d] = day.split("-").map(Number);
    if (!m) return String(y);
    const month = `${qfoto.MONTHS[m - 1]} ${y}`;
    if (!d) return month;
    const date = new Date(Date.UTC(2000, m - 1, d));
    date.setUTCFullYear(y); // (a year before 100 would otherwise be taken for one of the last century)
    return `${DAYS[date.getUTCDay()]} ${d} ${month}${time ? `, ${time.replace(/\.\d+$/, "")}` : ""}`;
  }

  /** Where the sun stands `+02:00` from: `UTC+2`, `UTC−4:30`. */
  function zone(offset) {
    const [, sign, hours, minutes] = /^([+-])(\d\d):(\d\d)$/.exec(offset) || [];
    if (!sign) return offset;
    if (!Number(hours) && !Number(minutes)) return "UTC";
    return `UTC${sign === "-" ? "−" : "+"}${Number(hours)}${minutes === "00" ? "" : `:${minutes}`}`;
  }

  /** 0.004 as `1/250 s`, 2.5 as `2.5 s`. */
  function seconds(time) {
    return time > 0 && time < 0.3 ? `1/${qfoto.number(Math.round(1 / time))} s` : `${Number(time.toFixed(1))} s`;
  }

  function size(bytes) {
    if (bytes < 1000) return `${bytes} bytes`;
    const [unit, by] = bytes < 1e6 ? ["KB", 1e3] : bytes < 1e9 ? ["MB", 1e6] : ["GB", 1e9];
    const n = bytes / by;
    return `${n < 10 ? n.toFixed(1) : Math.round(n)} ${unit}`;
  }

  const plain = (number, digits) => String(Number(number.toFixed(digits)));
  const degrees = (value, [more, less]) => `${plain(Math.abs(value), 5)}° ${value < 0 ? less : more}`;
  const position = (latitude, longitude) => `${degrees(latitude, "NS")}, ${degrees(longitude, "EW")}`;

  /** A maker and a model as one name: `NIKON CORPORATION` and `NIKON D90` as `NIKON D90`. */
  function camera(make, model) {
    if (!make || !model) return make || model;
    return qfoto.fold(model).startsWith(qfoto.fold(make).split(" ")[0]) ? model : `${make} ${model}`;
  }

  /** Sections of lines: `{ title, lines: [{ label, values: [{ text, part, title }], note, others }] }`.
   * `value(field, levels)` gives what to write in a query for a value with levels. */
  qfoto.about = (photo, value) => {
    const { pair } = qfoto.query;
    const p = photo;
    const text = (said, extra) => (said === undefined || said === "" ? [] : [{ text: String(said), ...extra }]);
    const linked = (field, levels, said) => ({ text: said ?? levels[levels.length - 1], part: pair(field, value(field, levels)) });
    const sections = [];
    const section = (title, ...lines) => {
      lines = lines.filter((line) => line.values.length);
      if (lines.length) sections.push({ title, lines });
    };
    const line = (label, values, more) => ({ label, values, ...more });

    const day = /^\d{4,}(-\d\d){0,2}/.exec(p.cx_date_taken || "")?.[0];
    const date = day ? { text: moment(p.cx_date_taken), part: pair("date", day) } : { text: "Undated", part: pair("missing", "date") };
    const place = [p.cx_country, p.cx_state_province, p.cx_city];
    const levels = (to) => place.slice(0, to).filter(Boolean);
    section(null, line("caption", text(p.cx_caption)), line("headline", text(p.cx_headline)));
    section(
      "When",
      line("date", [date], { note: KNOWN[p.cx_date_taken_precision] }),
      line("time zone", text(p.cx_date_taken_utc_offset && zone(p.cx_date_taken_utc_offset))),
      line("event", text(p.cx_event, { part: p.cx_event && pair("event", p.cx_event) })),
    );
    section("Who and what", line("people", (p.people || []).map((one) => (one.name ? one : { name: one })).map(({ name, link, written = [name] }) => ({ text: name, part: pair("person", name), link, as: written.filter((other) => other !== name) }))),
      line("tags", (p.tags || []).map((path) => ({ levels: path.split("|").filter(Boolean).map((name, k, all) => linked("tag", all.slice(0, k + 1))) }))),
      line("albums", (p.albums || []).map(({ name, part }) => ({ text: name, part }))));
    section(
      "Where",
      line("place", [...text(p.cx_sublocation), ...[3, 2, 1].filter((k) => place[k - 1]).map((k) => linked("place", levels(k)))]),
      line("position", p.cx_latitude === undefined ? [] : [{ text: position(p.cx_latitude, p.cx_longitude), at: [p.cx_latitude, p.cx_longitude] }]),
      line("height", p.cx_altitude_meters === undefined ? [] : text(`${plain(Math.abs(p.cx_altitude_meters), 0)} m ${p.cx_altitude_meters < 0 ? "below" : "above"} the sea`)),
    );
    const cameras = [p.cx_camera_make, p.cx_camera_model].filter(Boolean);
    const exposure = [p.cx_exposure_seconds && seconds(p.cx_exposure_seconds), p.cx_aperture && `ƒ/${plain(p.cx_aperture, 1)}`, p.cx_iso && `ISO ${p.cx_iso}`].filter(Boolean);
    section("Camera", line("camera", cameras.length ? [linked("camera", cameras, camera(p.cx_camera_make, p.cx_camera_model))] : []), line("lens", text(p.cx_lens_model)), line("exposure", text(exposure.join(" · ")))
    );
    const [folder, name] = [p.file_path.slice(0, Math.max(0, p.file_path.lastIndexOf("/"))), p.file_path.slice(p.file_path.lastIndexOf("/") + 1)];
    const pixels = p.cx_width && `${qfoto.number(p.cx_width)} × ${qfoto.number(p.cx_height)}`;
    const millions = p.cx_width && (p.cx_width * p.cx_height) / 1e6;
    section(
      "File",
      line("name", text(name)),
      line("folder", text(folder)),
      line("size", text([pixels && (p.media_kind === "video" || millions < 0.1 ? pixels : `${pixels} (${plain(millions, millions < 10 ? 1 : 0)} megapixels)`), p.file_size_bytes !== undefined && size(p.file_size_bytes)].filter(Boolean).join(", ") || undefined)),
      line("clip", text(p.clip && p.clip.slice(p.clip.lastIndexOf("/") + 1), { title: p.clip })),
      line("made from", text(p.converted_from && `${p.converted_from.toUpperCase()}: the original was made into this JPEG`)),
    );
    section(
      "More",
      line("source", text(p.cx_source)),
      line("software", text(p.cx_software)),
      line("serial number", text(p.cx_camera_serial_number)),
      line("country code", text(p.cx_country_code)),
      line("map datum", text(p.cx_gps_map_datum)),
      line("GPS version", text(p.cx_gps_version)),
      line("orientation", text(p.cx_orientation && (TURNED[p.cx_orientation] || p.cx_orientation))),
      line("sidecars", (p.sidecars || []).map((path) => ({ text: path.slice(path.lastIndexOf("/") + 1), title: path }))),
      line("changed", text(p.file_modified_at && moment(p.file_modified_at.replace("Z", "")) + " UTC")),
      line("added", text(p.added_at && moment(p.added_at.replace("Z", "")) + " UTC")),
      line("fingerprint", text(p.original_sha256)),
    );

    // Where sources disagreed: beside the line it is about, what was chosen from where, and the others.
    const all = sections.flatMap(({ lines }) => lines);
    for (const [field, source, sidecar, other] of p.conflicts || []) {
      const label = FIELDS[field] || field.replace(/^cx_/, "").replace(/_/g, " ");
      let about = all.find((one) => one.label === label);
      if (!about) {
        if (!sections.length || sections.at(-1).title !== "More") sections.push({ title: "More", lines: [] });
        all.push((about = line(label, text(p[field]))));
        sections.at(-1).lines.push(about);
      }
      const chosen = p.sources?.[field];
      (about.others ??= { chosen: chosen && from(...chosen), list: [] }).list.push({ text: said(field, other), from: from(source, sidecar) });
    }
    return sections;
  };

  /** A value that was not chosen, as the chosen one is written. */
  function said(field, value) {
    if (field === "cx_date_taken") return moment(value);
    if (field === "cx_date_taken_utc_offset") return zone(value);
    const number = Number(value);
    if (field === "cx_exposure_seconds" && number) return seconds(number);
    if (field === "cx_aperture" && number) return `ƒ/${plain(number, 1)}`;
    if (field === "cx_iso") return `ISO ${value}`;
    if (field === "cx_latitude" && value !== "") return degrees(number, "NS");
    if (field === "cx_longitude" && value !== "") return degrees(number, "EW");
    if (field === "cx_altitude_meters") return `${value} m`;
    return String(value);
  }

  /** `XMP-dc:Description` as people say it. */
  function from(tag, sidecar) {
    const [group, name] = tag.split(":");
    const kind = /^XMP/.test(group) ? "XMP" : /^(IFD|Exif|GPS|EXIF)/.test(group) ? (group === "GPS" ? "GPS" : "EXIF") : group;
    return `${kind} ${name ?? ""}`.trim() + (sidecar ? ", in the sidecar" : "");
  }

  Object.assign(qfoto.about, { moment, zone, seconds, size, position, camera });
})(typeof window === "undefined" ? globalThis : window);
