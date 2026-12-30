// A vault as the page knows it: the index of all notes at once, and the notes themselves by the piece.
"use strict";

reader.Vault = class {
  constructor(said, index) {
    this.key = said.key;
    this.name = said.name;
    this.about = said;
    Object.assign(this, index); // notes, aliases, written, weak, changed, gone, daily, tags, pieces, mark
    this.gone = new Set(index.gone);
    this.weak = new Set(index.weak);
    this.numbers = new Map(index.notes.map((address, number) => [address, number]));
  }

  static async open(said) {
    return new reader.Vault(said, await reader.load(`${said.key}/index`));
  }

  /** A note's own name. */
  title(number) {
    return this.notes[number].slice(this.notes[number].lastIndexOf("/") + 1);
  }

  /** Whose name this is: what they are called, and the address of their page in the box. */
  person(name) {
    const people = reader.people[this.key] ?? {};
    return Object.hasOwn(people, name) ? { name: people[name][0], href: people[name][1] } : null;
  }

  /** The folder it is in, and "" for the top. */
  folder(number) {
    return this.notes[number].slice(0, Math.max(0, this.notes[number].lastIndexOf("/")));
  }

  /** `on`: the day on which it is to be as it was. */
  address(number, at, on) {
    return reader.address({ vault: this.name, note: this.notes[number], on, at });
  }

  /** The number of the note of this address, however its capitals are written; -1 for none. */
  find(address) {
    if (this.numbers.has(address)) return this.numbers.get(address);
    const wanted = reader.folded(address);
    return this.notes.findIndex((one) => reader.folded(one) === wanted);
  }

  piece(number) {
    let low = 0, high = this.pieces.length;
    while (high - low > 1) {
      const middle = (low + high) >> 1;
      if (this.pieces[middle] <= number) low = middle; else high = middle;
    }
    return low;
  }

  /** The notes of a piece. When the vault was drawn anew since this page was opened, the page begins again. */
  async held(number) {
    const piece = await reader.load(`${this.key}/${number}`);
    if (piece.mark !== this.mark) { location.reload(); return new Promise(() => {}); }
    return piece;
  }

  /** The note itself. */
  async note(number) {
    const piece = await this.held(this.piece(number));
    return piece.notes[number - piece.first];
  }

  /** The folders that have notes in them. */
  folders() {
    this.having ??= [...new Set(this.notes.map((_, number) => this.folder(number)))].filter(Boolean);
    return this.having;
  }

  /** The folders, each with its folders and its notes, in the order of the notes. */
  tree() {
    if (this.root) return this.root;
    const made = (name, path) => ({ name, path, folders: new Map(), notes: [], many: 0 });
    this.root = made(this.name, "");
    this.notes.forEach((address, number) => {
      let at = this.root;
      const parts = address.split("/");
      at.many++;
      for (const part of parts.slice(0, -1)) {
        if (!at.folders.has(part)) at.folders.set(part, made(part, at.path ? `${at.path}/${part}` : part));
        at = at.folders.get(part);
        at.many++;
      }
      at.notes.push(number);
    });
    return this.root;
  }
};
