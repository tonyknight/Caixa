// A photo's metadata in plain words.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load } from "./load.mjs";

const qfoto = load("core", "query", "about");
const value = (field, levels) => qfoto.query.nested(levels);
/** Every line as `label: values`, and what each would find. */
const lines = (photo) => Object.fromEntries(qfoto.about({ file_path: "a.jpg", ...photo }, value).flatMap(({ lines }) => lines).map((one) => [one.label, one]));
const text = (line) => line?.values.map((one) => one.text ?? one.levels.map((level) => level.text).join(" > ")).join(" | ");
const finds = (line) => line.values.flatMap((one) => one.levels ?? [one]).map((one) => one.part && qfoto.query.writePart(one.part));

test("values are written as people write them", () => {
  const { moment, zone, seconds, size, position, camera } = qfoto.about;
  assert.equal(moment("2023-07-04T18:30:05.123"), "Tuesday 4 July 2023, 18:30:05");
  assert.equal(moment("2000-02-29T00:00"), "Tuesday 29 February 2000, 00:00");
  assert.equal(moment("1900-01-01"), "Monday 1 January 1900");
  assert.deepEqual([moment("1975"), moment("1975-08")], ["1975", "August 1975"]);
  assert.deepEqual(["+02:00", "-04:30", "+00:00", "odd"].map(zone), ["UTC+2", "UTC−4:30", "UTC", "odd"]);
  assert.deepEqual([0.004, 1 / 8000, 0.25, 0.5, 2.5, 30].map(seconds), ["1/250 s", "1/8,000 s", "1/4 s", "0.5 s", "2.5 s", "30 s"]);
  assert.deepEqual([999, 1500, 48213, 3_900_000, 48_000_000, 2.1e9].map(size), ["999 bytes", "1.5 KB", "48 KB", "3.9 MB", "48 MB", "2.1 GB"]);
  assert.equal(position(38.7169, -9.1399), "38.7169° N, 9.1399° W");
  assert.equal(position(-33.8, 151.2), "33.8° S, 151.2° E");
  assert.deepEqual([["NIKON CORPORATION", "NIKON D90"], ["Apple", "iPhone 6"], [undefined, "X"], ["Canon", undefined]].map((one) => camera(...one)), ["NIKON D90", "Apple iPhone 6", "X", "Canon"]);
});

test("a photo with everything", () => {
  const all = lines({
    file_path: "2023/7 - July/(2023-07-04) 18-30-05 [120].JPG", media_kind: "photo", file_size_bytes: 3912345, file_modified_at: "2024-01-02T03:04:05Z",
    added_at: "2026-12-24T10:00:00Z", converted_from: "heic", original_sha256: "ab".repeat(32), cx_width: 4032, cx_height: 3024, cx_orientation: 6,
    cx_date_taken: "2023-07-04T18:30:05.120", cx_date_taken_precision: "subsecond", cx_date_taken_utc_offset: "+01:00",
    cx_caption: "On the beach", cx_headline: "Summer", cx_event: "Lisbon 2023", cx_source: "A camera", cx_camera_make: "Canon", cx_camera_model: "Canon EOS R6",
    cx_camera_serial_number: "123", cx_lens_model: "50mm", cx_software: "GIMP", cx_aperture: 2.8, cx_exposure_seconds: 0.004, cx_iso: 200,
    cx_sublocation: "Castelo", cx_city: "Lisbon", cx_state_province: "Lisboa", cx_country: "Portugal", cx_country_code: "PRT", cx_latitude: 38.7169, cx_longitude: -9.1399,
    cx_altitude_meters: 12.4, cx_gps_map_datum: "WGS-84", cx_gps_version: "2.3.0.0", people: ["Ana Silva"], tags: ["Places|Portugal|Lisbon", "Smith, John"], sidecars: ["a/b.xmp"],
  });
  const said = Object.fromEntries(Object.entries(all).map(([label, line]) => [label, text(line)]));
  assert.deepEqual(said, {
    caption: "On the beach", headline: "Summer", date: "Tuesday 4 July 2023, 18:30:05", "time zone": "UTC+1", event: "Lisbon 2023", people: "Ana Silva",
    tags: "Places > Portugal > Lisbon | Smith, John", place: "Castelo | Lisbon | Lisboa | Portugal", position: "38.7169° N, 9.1399° W", height: "12 m above the sea",
    camera: "Canon EOS R6", lens: "50mm", exposure: "1/250 s · ƒ/2.8 · ISO 200", name: "(2023-07-04) 18-30-05 [120].JPG", folder: "2023/7 - July",
    size: "4,032 × 3,024 (12 megapixels), 3.9 MB", "made from": "HEIC: the original was made into this JPEG", source: "A camera", software: "GIMP", "serial number": "123",
    "country code": "PRT", "map datum": "WGS-84", "GPS version": "2.3.0.0", orientation: "stored on its side", sidecars: "b.xmp",
    changed: "Tuesday 2 January 2024, 03:04:05 UTC", added: "Thursday 24 December 2026, 10:00:00 UTC", fingerprint: "ab".repeat(32),
  });
  assert.deepEqual(finds(all.date), ["date:2023-07-04"]);
  assert.deepEqual(finds(all.tags), ["tag:Places", "tag:Places/Portugal", "tag:Places/Portugal/Lisbon", 'tag:"Smith, John"']);
  assert.deepEqual(finds(all.place), [undefined, "place:Portugal/Lisboa/Lisbon", "place:Portugal/Lisboa", "place:Portugal"]);
  assert.deepEqual([finds(all.event), finds(all.people), finds(all.camera)], [['event:"Lisbon 2023"'], ['person:"Ana Silva"'], ['camera:"Canon/Canon EOS R6"']]);
});

test("a photo with nothing, and with little", () => {
  const none = lines({ media_kind: "photo" });
  assert.deepEqual(Object.keys(none), ["date", "name"]);
  assert.deepEqual([text(none.date), finds(none.date)], ["Undated", ["missing:date"]]);
  const year = lines({ cx_date_taken: "1975", cx_date_taken_precision: "year", cx_city: "Lisbon" });
  assert.deepEqual([text(year.date), year.date.note, finds(year.date)], ["1975", "only the year is known", ["date:1975"]]);
  assert.deepEqual(finds(year.place), ["place:Lisbon"]);
  assert.equal(text(lines({ cx_altitude_meters: -3 }).height), "3 m below the sea");
});

test("where sources disagreed it says so", () => {
  const all = lines({
    cx_caption: "One", cx_date_taken: "2023-07-04T18:30:05", cx_iso: 200, cx_exposure_seconds: 0.01, cx_city: "Lisbon",
    sources: { cx_caption: ["XMP-dc:Description", 0], cx_city: ["IPTC:City", 0] },
    conflicts: [["cx_caption", "IPTC:Caption-Abstract", 0, "Two"], ["cx_caption", "XMP-dc:Description", 1, "Three"], ["cx_date_taken", "IFD0:ModifyDate", 0, "2024-01-01"],
      ["cx_exposure_seconds", "ExifIFD:ShutterSpeedValue", 0, "0.008"], ["cx_city", "XMP-photoshop:City", 0, "Lisboa"], ["cx_software", "XMP-xmp:CreatorTool", 0, "B"]],
  });
  assert.deepEqual(all.caption.others, { chosen: "XMP Description", list: [{ text: "Two", from: "IPTC Caption-Abstract" }, { text: "Three", from: "XMP Description, in the sidecar" }] });
  assert.deepEqual(all.date.others.list, [{ text: "Monday 1 January 2024", from: "EXIF ModifyDate" }]);
  assert.deepEqual(all.exposure.others.list, [{ text: "1/125 s", from: "EXIF ShutterSpeedValue" }]);
  assert.deepEqual(all.place.others.list, [{ text: "Lisboa", from: "XMP City" }]);
  assert.deepEqual([text(all.software), all.software.others.list], ["", [{ text: "B", from: "XMP CreatorTool" }]]);
});
