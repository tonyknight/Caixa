// Who or what a tag is, answered in the page, where the service keeps it: a person, something else, the same as another, or no tag at all.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make } = qvideo;

  /** Say it. The page has it at once, the vault as soon as it can. `same`: the other one that it is. */
  qvideo.answer = (page, store, tag, part, same) => {
    const { name } = store.tags;
    store.service.tag(name[tag], part, same === undefined ? null : name[same]);
    store.answered(tag, part, same);
    const said = { people: "is a person now.", subjects: "is something else than a person now.", none: "is no tag any more." };
    const gone = same !== undefined || part === "none";
    page.answered(store, gone && name[tag], same);
    page.tell(same === undefined ? `“${name[tag]}” ${said[part]}` : `“${name[tag]}” is “${name[same]}” now.`, gone ? undefined : ["Change …", () => qvideo.choosePart(page, store, tag, page.box.element ?? { x: innerWidth / 2, y: innerHeight / 2 })]);
  };

  /** Everything it can be, in a menu. */
  qvideo.choosePart = (page, store, tag, at) => {
    const now = store.tags.kind[tag];
    const one = (part, text, kind) => [text, () => now === kind || qvideo.answer(page, store, tag, part), now === kind];
    qvideo.menu([one("people", "A person", qvideo.PERSON), one("subjects", "Something else", qvideo.SUBJECT), null, ["The same as …", () => sameAs(page, store, tag, at)], ["No tag, only a remark", () => qvideo.answer(page, store, tag, "none")]], at);
  };

  async function sameAs(page, store, tag, at) {
    const { name, kind } = store.tags;
    let other = -1;
    const find = ({ who }) => {
      other = store.tagNamed(who);
      if (other < 0) throw new Error(`Nobody and nothing here is called “${who}”.`);
      if (other === tag) throw new Error("That is the same name.");
    };
    const choices = name.filter((_, one) => one !== tag && store.withTag.of(one).length);
    if (!(await qvideo.ask({ title: `“${name[tag]}” is another name of …`, fields: [{ name: "who", label: "Who, or what", needed: true, choices }], button: "It is the same", save: find }))) return;
    const say = (part) => qvideo.answer(page, store, tag, part, other);
    if (kind[other] !== qvideo.NOT_SAID) return say(kind[other] === qvideo.PERSON ? "people" : "subjects");
    qvideo.menu([[`“${name[other]}” is a person`, () => say("people")], [`“${name[other]}” is something else`, () => say("subjects")]], at);
  }

  /** The buttons beneath one that needs an answer. */
  qvideo.answers = (page, store, tag) => {
    const name = store.tags.name[tag];
    const button = (text, label, onclick) => make("button.button", { type: "button", "aria-label": label, onclick }, text);
    return make("div.answers", { role: "group", "aria-label": `Who or what is ${name}?` },
      button("Person", `${name} is a person`, () => qvideo.answer(page, store, tag, "people")),
      button("Other", `${name} is something else`, () => qvideo.answer(page, store, tag, "subjects")),
      button("…", `More answers about ${name}`, ({ currentTarget }) => qvideo.choosePart(page, store, tag, currentTarget)));
  };
})(typeof window === "undefined" ? globalThis : window);
