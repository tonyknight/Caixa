// What plays, and what comes after it.
import assert from "node:assert/strict";
import { test } from "node:test";
import { load } from "./load.mjs";

const { Queue } = load("queue");

/** Chance that is the same on every run. */
function chance(seed = 7) {
  return () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
}
const queue = (items, at) => {
  const made = new Queue(chance());
  made.set(items, at);
  return made;
};
const all = (made) => made.entries.map(({ item }) => item).join("");
/** Everything heard until the end, or as many as asked. */
const heard = (made, most = 50) => {
  let text = made.current;
  for (let k = 1; k < most; k++) {
    const next = made.next(true);
    if (next === undefined) break;
    text += next;
  }
  return text;
};

test("one after another, to the end", () => {
  assert.equal(heard(queue("abcd")), "abcd");
  assert.equal(heard(queue("abcd", 2)), "cd");
  assert.equal(heard(queue("abc"), 2), "ab");
  assert.equal(new Queue().current, undefined);
  assert.equal(new Queue().next(), undefined);
});

test("what comes next is known before", () => {
  const made = queue("abc", 1);
  assert.equal(made.peek(), "c");
  made.next(true);
  assert.equal(made.peek(), undefined);
  made.repeat = "all";
  assert.equal(made.peek(), "a");
});

test("repeating all, or one", () => {
  const made = queue("abc");
  made.repeat = "all";
  assert.equal(heard(made, 7), "abcabca");
  made.repeat = "one";
  assert.equal(heard(made, 3), "aaa");
  assert.equal(made.next(), "b"); // passed over by hand, it goes on
});

test("back", () => {
  const made = queue("abc", 1);
  assert.equal(made.previous(), "a");
  assert.equal(made.previous(), "a");
  made.repeat = "all";
  assert.equal(made.previous(), "c");
});

test("shuffled, everything plays once before anything comes again", () => {
  const made = queue("abcdefgh", 3);
  made.shuffle(true);
  assert.equal(made.current, "d");
  const once = heard(made);
  assert.notEqual(once, "dabcefgh");
  assert.equal([...once].sort().join(""), "abcdefgh");
  made.repeat = "all";
  const again = heard(made, 17).slice(1);
  for (const round of [again.slice(0, 8), again.slice(8)]) assert.equal([...round].sort().join(""), "abcdefgh");
  assert.notEqual(again[0], once.at(-1));
});

test("no longer shuffled, it goes on from the same song in the first order", () => {
  const made = queue("abcdefgh", 3);
  made.shuffle();
  made.next();
  const now = made.current;
  made.shuffle();
  assert.equal(all(made), "abcdefgh");
  assert.equal(made.current, now);
});

test("shuffled from the start, it begins anywhere", () => {
  const made = new Queue(chance(3));
  made.shuffled = true;
  const firsts = new Set(Array.from({ length: 30 }, () => made.set("abcdefgh")));
  assert.ok(firsts.size > 3);
  assert.equal(made.set("abcdefgh", 5), "f"); // unless one was chosen
});

test("something more, next or last", () => {
  const made = queue("abc", 1);
  made.addNext("xy");
  made.addLast("z");
  assert.equal(all(made), "abxycz");
  assert.equal(made.current, "b");
  made.shuffle();
  made.addNext("q");
  assert.equal(made.peek(), "q");
  made.shuffle();
  assert.equal(all(made), "abqxycz");
  const empty = new Queue();
  empty.addNext("k");
  assert.equal(empty.current, "k");
});

test("taken out and moved, the current one stays the current one", () => {
  const made = queue("abcdef", 2);
  made.remove(0);
  assert.deepEqual([all(made), made.current], ["bcdef", "c"]);
  made.move(4, 0);
  assert.deepEqual([all(made), made.current], ["fbcde", "c"]);
  made.move(0, 4);
  assert.deepEqual([all(made), made.current], ["bcdef", "c"]);
  made.move(1, 3);
  assert.deepEqual([all(made), made.current], ["bdecf", "c"]);
  made.shuffle();
  made.shuffle();
  assert.deepEqual([all(made), made.current], ["bdecf", "c"]);
});

test("what stands beside what plays, and beside what follows", () => {
  const made = queue("abcd", 1);
  assert.deepEqual(made.beside("b"), ["a", "c"]);
  assert.deepEqual(made.beside(made.peek()), ["b", "d"]);
  assert.deepEqual(queue("abcd", 0).beside("a"), ["b"]);
  made.shuffle(true);
  assert.deepEqual(made.beside(made.current), []);
});

test("next goes after the current one, also in a very long queue", () => {
  const made = new Queue(chance());
  made.set(Array.from({ length: 200000 }, (_, k) => k), 1000);
  made.addNext([-1, -2]);
  assert.deepEqual(made.entries.slice(1000, 1004).map(({ item }) => item), [1000, -1, -2, 1001]);
  made.shuffle();
  made.shuffle();
  assert.deepEqual(made.entries.slice(1000, 1004).map(({ item }) => item), [1000, -1, -2, 1001]);
});

test("what plays is not removed, and stays when the rest goes", () => {
  const made = queue("abcd", 2);
  made.remove(2);
  assert.equal(all(made), "abcd");
  made.remove(0);
  assert.deepEqual([all(made), made.current], ["bcd", "c"]);
  made.clear();
  assert.deepEqual([all(made), made.current, made.next()], ["c", "c", undefined]);
  const none = new Queue(chance());
  none.clear();
  assert.deepEqual([none.size, none.current], [0, undefined]);
});

test("it is the same the next time, without what is gone", () => {
  const made = queue("abcdefgh", 3);
  made.repeat = "all";
  made.shuffle();
  made.next();
  const kept = JSON.parse(JSON.stringify(made.keep((item) => item.toUpperCase(), 100)));
  const again = new Queue(chance());
  again.restore(kept, kept.items.map((one) => (one === "A" ? undefined : one.toLowerCase())));
  assert.equal(all(again), all(made).replace("a", ""));
  assert.deepEqual([again.current, again.shuffled, again.repeat], [made.current, true, "all"]);
  again.shuffle();
  assert.equal(all(again), "bcdefgh");
  // of a long one, what is near the current one
  const long = queue(Array.from({ length: 1000 }, (_, k) => k), 500);
  const some = long.keep((item) => item, 100);
  assert.deepEqual([some.items.length, some.items[some.at], some.at], [100, 500, 5]);
});
