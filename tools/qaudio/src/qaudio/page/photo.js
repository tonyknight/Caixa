// A photo for an artist or a show, with the service: a picture is dropped onto them, or chosen. It becomes a file of the vault, where one
// put there by hand would be, and no look-up replaces it (the Rules, section 14).
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make, icon } = qaudio;
  const LARGEST = 20 * 1024 * 1024; // bytes
  const KINDS = "image/jpeg,image/png,image/webp,image/gif,image/bmp,image/tiff";
  const whose = new WeakMap(); // an element: the vault, and who is on it

  /** What is dropped onto the element is a photo of this one. */
  qaudio.takesPhoto = (store, place, element) => {
    if (store.service) whose.set(element, [store, place]);
    return element;
  };

  /** A picture of someone, with a button that asks for a photo of them; the page has it once there is a service. */
  qaudio.withPhoto = (page, store, place, picture, small = false) => {
    if (!store.service) return picture;
    const said = store.names.picture.has(place) ? "Change the photo" : "Add a photo";
    const button = make(small ? "button.give.round" : "button.give.button", { type: "button", "data-hold": `photo ${place}`, "aria-label": `${said} of ${store.names.name[place]}`, title: small && said, onclick: () => qaudio.choosePhoto(page, store, place) }, icon("photo"), !small && said);
    return qaudio.takesPhoto(store, place, make(`div.giving${store.names.picture.has(place) ? ".has" : ""}`, {}, picture, button));
  };

  /** Let a file be chosen. */
  qaudio.choosePhoto = (page, store, place) => {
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

  /** Make a file the photo of someone. Another one is only replaced when that is really meant. */
  async function give(page, store, place, file) {
    const name = store.names.name[place];
    const instead = store.names.picture.get(place) ?? null;
    if (file.size > LARGEST) return page.tell("This file is too large for a photo: 20 MB is the most.");
    const save = async () => {
      const image = await read(file);
      store.setPictures(place, await store.service.ask({ photo: { of: store.names.ids[place], name, image, instead } }));
    };
    if (instead) {
      if (!(await qaudio.ask({ title: `Another photo of “${name}”?`, text: "It takes the place of the one that is there now, whose file is deleted.", button: "Replace it", save }))) return;
    } else {
      try {
        await save();
      } catch (error) {
        return page.tell(error.message);
      }
    }
    page.follow(true);
    page.tell(`“${name}” has a new photo.`);
  }

  /** Take what is dropped. A picture that misses would open in place of the page, and end the music: nothing comes of it. */
  qaudio.photoDrops = (page) => {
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
