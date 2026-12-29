// The page's address.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load } from "./load.mjs";

const { place } = load("core", "address");

test("what is written is read back", () => {
  const state = { artist: "Tin/Drum & 100%", subject: "What? A: Song, #1", sort: "year" };
  assert.equal(place.write(state), "#artist=Tin/Drum+%26+100%25&subject=What%3F+A:+Song,+%231&sort=year");
  assert.deepEqual(place.read(place.write(state)), state);
});

test("a link written by hand is understood", () => {
  assert.deepEqual(place.read("#artist=The Paper Lanterns&colour=blue&q=100%&view="), { artist: "The Paper Lanterns", q: "100%" });
  assert.deepEqual(place.read(""), {});
  assert.equal(place.write({}), "#");
});
