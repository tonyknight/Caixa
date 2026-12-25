// Where a player is in a song that was decoded: to the very sample, or not at all.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load } from "./load.mjs";

const { placeIn } = load("core", "exact");
let seed = 7;
const chance = () => ((seed = (seed * 16807) % 2147483647) / 2147483647) * 2 - 1;
const noise = (many, loud = 0.3) => Float32Array.from({ length: many }, () => chance() * loud);
const part = ([left, right], at) => Float32Array.from({ length: 2048 }, (_, k) => (left[at + k] + right[at + k]) / 2);

test("the place is found to the sample, wherever the guess is", () => {
  const song = [noise(60000), noise(60000)];
  for (const [at, guess] of [[20000, 20000], [20000, 14001], [20000, 25999], [0, -900], [57952, 59000]]) assert.equal(placeIn(song, part(song, at), guess), at);
  assert.equal(placeIn([song[0]], song[0].slice(5000, 7048), 5100), 5000);
});

test("a little noise does not matter, something else is not found", () => {
  const song = [noise(60000), noise(60000)];
  const heard = part(song, 30000).map((one) => one + chance() * 0.003);
  assert.equal(placeIn(song, heard, 30400), 30000);
  assert.equal(placeIn(song, part(song, 30000), 40000), -1); // too far away
  assert.equal(placeIn(song, noise(2048), 30000), -1);
  assert.equal(placeIn(song, new Float32Array(2048), 30000), -1); // silence
});

test("in a sound that repeats itself, the nearest place", () => {
  const tone = Float32Array.from({ length: 60000 }, (_, k) => Math.sin((k / 100) * 2 * Math.PI) * 0.4);
  assert.equal(placeIn([tone], tone.slice(30000, 32048), 30020), 30000);
});
