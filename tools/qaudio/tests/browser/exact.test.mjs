// With the service, songs of an album are joined to the very sample, and what is quiet is turned up. What comes out of the page is recorded, and
// compared with the sound as it was before it was cut into songs.
import assert from "node:assert/strict";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, afterEach, before, test } from "node:test";
import { python } from "../page/load.mjs";
import { opened, serve } from "./open.mjs";

const PIECE = 263001; // samples: about six seconds
const CUT = `
import subprocess, sys
from pathlib import Path
sys.path[:0] = ["src", "tests"]
from qaudio import importer
from qaudio.vault import Vault
root = Path(sys.argv[1])
piece = int(sys.argv[2])
sounds = root / "sounds"
sounds.mkdir()
def make(name, *how, **tags):
    said = [word for tag, value in tags.items() for word in ("-metadata", f"{tag}={value}")]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *how, *said, str(sounds / name)], check=True)
heard = "aevalsrc=0.2*sin(2*PI*(200*t+30*t*t))+0.05*sin(2*PI*731.3*t)|0.2*sin(2*PI*(210*t+30*t*t)):s=44100"
make("whole.flac", "-f", "lavfi", "-i", heard, "-t", "24", title="Whole", artist="Rui Prado", album="Whole")
KINDS = {"flac": [], "mp3": ["-b:a", "320k"], "m4a": ["-b:a", "256k", "-movie_timescale", "44100"]}
for kind, how in KINDS.items():
    for k in range(3):
        cut = f"atrim=start_sample={k * piece}:end_sample={(k + 1) * piece},asetpts=PTS-STARTPTS"
        make(f"{k + 1}.{kind}", "-i", str(sounds / "whole.flac"), "-af", cut, *how, title=f"{kind} {k + 1}", artist="Rui Prado", album=f"Cut {kind}", track=k + 1)
with Vault.create(root / "Vault") as vault:
    importer.take_in(vault, sounds)
`;

let folder, made, served;
before(async () => {
  folder = mkdtempSync(join(tmpdir(), "qaudio #3 "));
  python("-c", CUT, folder, String(PIECE));
  made = await opened(join(folder, "Vault"));
  served = await serve(made.root);
  writeFileSync(join(made.root, ".qaudio/page/app/recorder.js"), RECORDER);
});
after(async () => {
  await served?.stop();
  await made?.close();
  rmSync(folder, { recursive: true, force: true });
});
afterEach(() => made?.tidy());

// It works beside the page, and so loses nothing when the page is busy.
const RECORDER = `
registerProcessor("recorder", class extends AudioWorkletProcessor {
  heard = [new Float32Array(4096), new Float32Array(4096)];
  many = 0;
  process([[left, right = left]]) {
    for (const [k, one] of [left ?? new Float32Array(128), right ?? new Float32Array(128)].entries()) this.heard[k].set(one, this.many);
    this.many = (this.many + 128) % 4096;
    if (!this.many) this.port.postMessage(this.heard);
    return true;
  }
});`;

/** Open it, play an album from one of its songs with a click, and record what is heard. */
async function play(album, at = 0) {
  const page = await made.open(`#album=${encodeURIComponent(album)}&artist=Rui Prado`, { at: served.address });
  await page.evaluate(async () => {
    const { exact } = qaudio.page.player;
    window.recorded = [];
    exact.context = new AudioContext({ sampleRate: 44100, latencyHint: "playback" });
    await exact.context.audioWorklet.addModule(".qaudio/page/app/recorder.js");
    const { connect } = exact;
    exact.connect = function () {
      connect.call(this);
      if (window.recorder || !this.out) return;
      window.recorder = new AudioWorkletNode(this.context, "recorder");
      window.recorder.port.onmessage = ({ data }) => window.recorded.push(data);
      this.out.connect(window.recorder).connect(this.context.destination);
    };
    /** How far what was recorded is from the uncut sound, or from these songs one after the other, at most, in each tenth of a second; from the place where they agree. `times`: louder. */
    window.compare = async (from, many, times = 1, titles = ["Whole"]) => {
      const { store } = qaudio.page;
      const songs = [];
      for (const title of titles) songs.push(await exact.context.decodeAudioData(await (await fetch(store.sound(store.order.find((one) => store.title(one) === title)))).arrayBuffer()));
      const whole = [0, 1].map((k) => Float32Array.from(songs.flatMap((song) => [...song.getChannelData(k)])));
      const [left, right] = [0, 1].map((k) => {
        const all = new Float32Array(window.recorded.length * 4096);
        window.recorded.forEach((one, n) => all.set(one[k], n * 4096));
        return all;
      });
      const first = left.findIndex((one) => Math.abs(one) > 0.01) + 6000;
      const heard = Float32Array.from({ length: 2048 }, (_, k) => (left[first + k] + right[first + k]) / 2 / times);
      let place = -1;
      for (let guess = from + 5000; guess < from + 100000 && place < 0; guess += 10000) place = qaudio.placeIn(whole, heard, guess);
      const wrong = [];
      for (let k = 0; k < many; k++) {
        const tenth = Math.floor(k / 4410);
        for (const [n, all] of [left, right].entries()) wrong[tenth] = Math.max(wrong[tenth] ?? 0, Math.abs(all[first + k] - whole[n][place + k] * times));
      }
      return { place, wrong, lengths: songs.map(({ length }) => length) };
    };
  });
  await page.locator(".song[id]").nth(at).locator(".cell.length").dblclick();
  return page;
}
const title = (page) => page.locator(".player .name").textContent();
const until = (page, name, time) => page.waitForFunction(([name, time]) => document.querySelector(".player .name").textContent === name && qaudio.page.player.time > time, [name, time], { timeout: 20000 });

// (Of MP3 and AAC the first and last samples are not quite what they were: a coder knows nothing of the song beside.)
for (const kind of ["flac", "mp3", "m4a"]) {
  test(`three songs of an album sound as one: ${kind}`, async () => {
    const page = await play(`Cut ${kind}`);
    await until(page, `${kind} 3`, 2);
    const titles = kind === "flac" ? undefined : [1, 2, 3].map((k) => `${kind} ${k}`);
    const { place, wrong, lengths } = await page.evaluate(([many, titles]) => compare(0, many, 1, titles), [2 * PIECE + 60000, titles]);
    assert.ok(place > 0 && place < 60000, `found at ${place}`);
    if (titles) assert.deepEqual(lengths, Array(3).fill(PIECE));
    assert.ok(Math.max(...wrong) < 0.0001, `wrong by ${wrong.map((one) => one.toFixed(4))}`);
    assert.deepEqual(page.complaints, []);
  });
}

test("a song is taken over, paused, gone on with, and heard from another place", async () => {
  const page = await play("Cut flac");
  await page.waitForFunction(() => qaudio.page.player.exact.next, undefined, { timeout: 5000 });
  await page.evaluate(() => qaudio.page.player.pause());
  const at = await page.evaluate(() => qaudio.page.player.time);
  await page.waitForTimeout(300);
  assert.equal(await page.evaluate(() => qaudio.page.player.time), at);
  await page.evaluate(() => ((window.recorded = []), qaudio.page.player.resume()));
  await page.waitForFunction((at) => qaudio.page.player.time > at + 0.5, at);
  const on = await page.evaluate(([from]) => compare(from, 15000), [Math.round(at * 44100)]);
  assert.ok(Math.abs(on.place / 44100 - at) < 0.2 && Math.max(...on.wrong) < 0.001, JSON.stringify([at, on]));
  await page.evaluate(() => {
    qaudio.page.player.seek(4.5);
    window.recorded = [];
  });
  await until(page, "flac 2", 0.6);
  const { place, wrong } = await page.evaluate((from) => compare(from, 80000), 198450);
  assert.ok(place > 198450 && Math.max(...wrong) < 0.001, `${place}: ${wrong}`);
  // Another album, by a click: nothing of the first is heard any more.
  await page.goto(`${served.address}#album=Whole&artist=Rui Prado`);
  await page.getByRole("heading", { name: "Whole" }).waitFor();
  await page.locator(".song[id]").first().locator(".cell.length").dblclick();
  assert.equal(await title(page), "Whole");
  await page.waitForTimeout(150);
  await page.evaluate(() => (window.recorded = []));
  await page.waitForFunction(() => qaudio.page.player.time > 1.2);
  const other = await page.evaluate(() => compare(0, 30000));
  assert.ok(Math.max(...other.wrong) < 0.001, `${other.wrong}`);
});

test("the queue is changed while the next is waiting: that one is not heard", async () => {
  const page = await play("Cut flac");
  await page.waitForFunction(() => qaudio.page.player.exact.next, undefined, { timeout: 5000 });
  await page.evaluate(() => {
    const { store, queue, player } = qaudio.page;
    const row = store.order.find((one) => store.title(one) === "flac 3");
    qaudio.page.addToQueue(store, [row], true);
    window.next = [queue.peek().row ?? null, player.exact.next];
  });
  await until(page, "flac 3", 0.8);
  const { place, wrong } = await page.evaluate(() => {
    window.recorded = window.recorded.slice(-7);
    return compare(2 * 263001, 20000);
  });
  assert.ok(place > 2 * PIECE && Math.max(...wrong) < 0.001, `${place}: ${wrong}`);
});

test("what is quiet is turned up, as far as its peak allows; an album by the same for all of it", async () => {
  const page = await play("Cut flac", 2);
  await page.evaluate(() => {
    const { page: it } = qaudio;
    const { store } = it;
    const rows = store.order.filter((row) => store.title(row).startsWith("flac"));
    const whole = store.order.find((row) => store.title(row) === "Whole");
    for (const row of [...rows, whole]) Object.assign(store, { loudness: 0 }), (store.loud[row] = store.said.loudness - 12), (store.peak[row] = -30);
    store.albums.loud[store.album[rows[0]]] = store.said.loudness - 12;
    store.peak[rows[1]] = -7; // so all of them by six decibels only
    window.gains = [rows, [whole]].map((some) => Array.from(some, (row) => (20 * Math.log10(store.gain(row, some.length > 1))).toFixed(1)));
    window.recorded = [];
    it.play(store, [whole]);
  });
  assert.deepEqual(await page.evaluate(() => window.gains), [["6.0", "6.0", "6.0"], ["12.0"]]);
  await page.waitForFunction(() => qaudio.page.player.time > 0.8);
  const { wrong } = await page.evaluate(() => ((window.recorded = window.recorded.slice(3)), compare(0, 15000, 10 ** (12 / 20))));
  assert.ok(Math.max(...wrong) < 0.004, `${wrong}`);
  await page.evaluate(() => (qaudio.page.setVolume(0), (window.recorded = [])));
  await page.waitForFunction(() => window.recorded.length > 1 && window.recorded.slice(-2).every(([left]) => left.every((one) => Math.abs(one) < 1e-4))); // silence
  assert.ok(await page.evaluate(() => qaudio.page.player.playing));
});
