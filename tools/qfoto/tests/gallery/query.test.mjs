// The query's form: read, written again, and said to be wrong. `queries.json` has the cases.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";
import { HERE, load } from "./load.mjs";

const { query, QueryError, FIELDS } = load("core", "query");
const cases = JSON.parse(readFileSync(join(HERE, "../photos/queries.json"), "utf8"));

test("a query read and written again is the same query", () => {
  for (const [text] of cases.queries) {
    const once = query.write(query.parse(text));
    assert.equal(query.write(query.parse(once)), once);
    // (but for capitals in a field's name, and quotes that are not needed)
    if (!/^[A-Z]+:|Video/.test(text)) assert.equal(once, text);
  }
});

test("there is one way to write what may be typed in several", () => {
  for (const [text, written] of cases.canonical) {
    if (written === null) assert.throws(() => query.parse(text), QueryError);
    else assert.equal(query.write(query.parse(text)), written);
  }
});

test("any value survives being written and read", () => {
  const hard = ["a", "a b", "a,b", '"', '\\', 'a\\', 'a\\"b', '"a" b', "a\\\\ b", "-x", "x:y", "a/b", "São, “x”", "\\/", "a\\ b\\"];
  for (const field of ["person", "event", "album"]) {
    for (const value of hard) {
      for (const not of [false, true]) {
        const [part] = query.parse(query.write([query.pair(field, value, not)]));
        assert.deepEqual([part.field, part.values, part.not], [field, [value], not]);
      }
    }
  }
  for (const name of hard) {
    for (const top of [false, true]) {
      const [part] = query.parse(query.write([query.pair("tag", query.nested([name, "x", name], top))]));
      assert.deepEqual(query.levels(part.values[0]), { names: [name, "x", name], top });
    }
  }
});

test("what cannot be read says which part, and why", () => {
  for (const [text, part, why] of cases.wrong) {
    assert.throws(
      () => query.parse(text),
      (error) => {
        assert.ok(error instanceof QueryError, `${text}: ${error.stack}`);
        assert.equal(text.slice(error.from, error.to), part, text);
        assert.ok(error.message.includes(why), `${text}: ${error.message}`);
        return true;
      },
    );
  }
});

test("every field has a case", () => {
  for (const field of Object.keys(FIELDS)) {
    if (field !== "album") assert.ok(cases.queries.some(([text]) => text.includes(`${field}:`)), field);
  }
});
