// A picture for an artist, with the service: it is dropped onto them, or chosen. It becomes a file of the vault, where one put there by hand
// would be, and no look-up replaces it (the Rules, section 16).
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make, icon } = qvideo;
  const LARGEST = 20 * 1024 * 1024; // bytes
  const KINDS = "image/jpeg,image/png,image/webp,image/gif,image/bmp,image/tiff";
  const whose = new WeakMap(); // an element: the vault, and who is on it

  /** What is dropped onto the element is a picture of this one. */
  qvideo.takesPicture = (store, place, element) => {
    if (store.service) whose.set(element, [store, place]);
    return element;
  };

  /** A picture of someone, with a button that asks for one; the page has it once there is a service. */
  qvideo.withPicture = (page, store, place, picture, small = false) => {
    if (!store.service) return picture;
    const said = store.names.pictures.has(place) ? "Change the picture" : "Add a picture";
    const button = make(small ? "button.give.round" : "button.give.button", { type: "button", "data-hold": `picture ${place}`, "aria-label": `${said} of ${store.names.name[place]}`, title: small && said, onclick: () => qvideo.choosePicture(page, store, place) }, icon("photo"), !small && said);
    return qvideo.takesPicture(store, place, make(`div.giving${store.names.pictures.has(place) ? ".has" : ""}`, {}, picture, button));
  };

  /** Let a file be chosen. */
  qvideo.choosePicture = (page, store, place) => {
    const input = make("input", { type: "file", accept: KINDS, hidden: true, onchange: () => (input.remove(), give(page, store, place, input.files[0])), oncancel: () => input.remove() });
    document.body.append(input); // (some browsers forget one that is nowhere)
    input.click();
  };

  const read = (file) =>
    new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.slice(reader.result.indexOf(",") + 1));
      reader.onerror = () => reject(new Error("This file cannot be read."));
      reader.readAsDataURL(file);
    });

  /** Make a file the picture of someone. Another one is only replaced when that is really meant. */
  async function give(page, store, place, file) {
    const name = store.names.name[place];
    const instead = store.names.pictures.get(place) ?? null;
    if (file.size > LARGEST) return page.tell("This file is too large for a picture: 20 MB is the most.");
    const save = async () => {
      const image = await read(file);
      store.setPicture(place, await store.service.ask({ picture: { of: store.names.ids[place], name, image, instead } }));
    };
    if (instead) {
      if (!(await qvideo.ask({ title: `Another picture of “${name}”?`, text: "It takes the place of the one that is there now, whose file is deleted.", button: "Replace it", save }))) return;
    } else {
      try {
        await save();
      } catch (error) {
        return page.tell(error.message);
      }
    }
    page.follow(true);
    page.tell(`“${name}” has a new picture.`);
  }

  /** Take what is dropped. A picture that misses would open in place of the page, and end what plays: nothing comes of it. */
  qvideo.pictureDrops = (page) => {
    let own = false; // something of the page is dragged, such as a link
    let over;
    const mark = (element) => {
      if (element === over) return;
      over?.classList.remove("dropping");
      over = element;
      over?.classList.add("dropping");
    };
    const under = ({ target }) => {
      for (let element = target; element; element = element.parentElement) if (whose.has(element)) return element;
    };
    const comes = ({ dataTransfer, target }) => !own && (dataTransfer.types.includes("Files") || (dataTransfer.types.includes("text/uri-list") && !target.matches?.("input, textarea")));
    document.addEventListener("dragstart", () => (own = true));
    document.addEventListener("dragend", () => (own = false));
    document.addEventListener("dragover", (event) => {
      if (!comes(event)) return;
      event.preventDefault();
      const element = under(event);
      event.dataTransfer.dropEffect = element ? "copy" : "none";
      mark(element);
    });
    document.addEventListener("dragleave", ({ relatedTarget }) => relatedTarget ?? mark());
    document.addEventListener("drop", (event) => {
      mark();
      if (!comes(event)) return;
      event.preventDefault();
      const element = under(event);
      if (!element) return;
      const files = [...event.dataTransfer.files];
      const file = files.find(({ type }) => type.startsWith("image/")) ?? files[0];
      if (!file) return page.tell("Only the address of the picture came. Save the picture as a file, and drop that.");
      give(page, ...whose.get(element), file);
    });
  };
})(typeof window === "undefined" ? globalThis : window);
