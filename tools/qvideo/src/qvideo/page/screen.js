// What a video is watched on: large where it is looked at, and small in the corner everywhere else. It is one element that
// stays where it is in the page, as a video that is moved to another place would stop.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make, icon } = qvideo;
  const STILL = 2500; // milliseconds without a movement, until nothing lies on the picture any more

  class Screen {
    /** `page` does what the buttons say. */
    constructor(page) {
      this.page = page;
      const { player } = page;
      const button = (name, label, act) => make(`button.round.${name}`, { type: "button", "aria-label": label, title: label, onclick: act }, icon(name));
      this.play = button("play", "Play", () => page.toggle());
      this.previous = button("previous", "Previous", () => page.previous());
      this.next = button("next", "Next", () => page.next());
      this.silence = button("loud", "Mute", () => page.mute());
      this.volume = make("input.slider.volume", { type: "range", min: "0", max: "1", step: "0.01", value: "1", "aria-label": "Volume", oninput: () => page.setVolume(Number(this.volume.value)) });
      this.shuffle = button("shuffle", "Shuffle", () => page.shuffle());
      this.repeat = button("repeat", "Repeat", () => page.repeat());
      this.speed = make("button.speed", { type: "button", title: "Speed", "aria-haspopup": "menu", onclick: () => page.askSpeed(this.speed) });
      this.coming = button("queue", "Queue", () => page.toggleQueue());
      this.shrink = button("window", "Small window", () => page.shrink());
      this.full = button("full", "Full screen", () => page.full());
      this.close = button("close", "Stop", () => page.stop());
      this.place = make("input.slider", { type: "range", min: "0", max: "0", step: "any", value: "0", "aria-label": "Place in the video" });
      this.peek = make("div.peek", { hidden: true, "aria-hidden": "true" });
      this.gone = make("span.time", {}, "0:00");
      this.whole = make("span.time", {}, "0:00");
      this.name = make("a.name");
      this.why = make("div.why-not", { role: "alert", hidden: true });
      this.film = player.film;
      this.film.tabIndex = -1;
      this.element = make("section.screen", { role: "region", "aria-label": "Player", hidden: true }, this.film, this.why,
        make("div.above", {}, this.name, this.close),
        make("div.beneath", {}, make("div.along", {}, this.gone, make("div.track", {}, this.place, this.peek), this.whole),
          make("div.buttons", {}, make("div", {}, this.silence, this.volume), make("div", {}, this.shuffle, this.previous, this.play, this.next, this.repeat), make("div", {}, this.speed, this.coming, this.shrink, this.full))));
      this.film.addEventListener("click", ({ pointerType }) => {
        if (!this.large) return page.look();
        return pointerType === "touch" && this.rested ? this.wake() : page.toggle(); // (a finger brings the buttons back first)
      });
      this.film.addEventListener("dblclick", () => this.large && page.full());
      for (const name of ["pointermove", "pointerdown", "keydown", "focusin"]) this.element.addEventListener(name, () => this.wake());
      this.element.addEventListener("pointerleave", () => this.rest());
      this.place.addEventListener("input", () => {
        this.held = true; // while it is moved by hand, it does not follow the video
        this.times(Number(this.place.value));
      });
      this.place.addEventListener("change", () => {
        this.held = false;
        player.seek(Number(this.place.value));
      });
      this.place.addEventListener("pointermove", ({ clientX }) => this.look(clientX));
      this.place.addEventListener("pointerleave", () => (this.peek.hidden = true));
      document.addEventListener("fullscreenchange", () => this.update());
    }

    get isFull() {
      return document.fullscreenElement === this.element;
    }

    /** `large`, where the video is looked at; else in the corner, when something is on. */
    put(large) {
      this.large = large;
      this.element.hidden = !this.page.player.item;
      this.element.classList.toggle("large", large);
      this.element.classList.toggle("small", !large);
      if (!large && this.isFull) document.exitFullscreen();
    }

    /** Another video. */
    show({ store, row }) {
      this.held = false;
      this.peek.hidden = true;
      this.film.setAttribute("aria-label", store.title(row));
      this.name.textContent = store.title(row);
      this.name.href = this.page.address(store, { video: store.mark(row) });
      this.fails("");
      this.wake();
    }

    /** Say why nothing can be seen; "" when it can. */
    fails(why, ...more) {
      this.why.hidden = !why;
      this.why.replaceChildren(...(why ? [make("p", {}, why), ...more] : []));
      this.element.classList.toggle("broken", Boolean(why));
    }

    // --- what lies on the picture ---

    /** Something moved: the buttons are there, for a while. */
    wake() {
      this.rested = false;
      this.element.classList.remove("rested");
      clearTimeout(this.resting);
      this.resting = setTimeout(() => this.rest(), STILL);
    }

    /** They go while it plays, unless somebody uses them. */
    rest() {
      if (this.rested || !this.page.player.playing || this.held || !this.peek.hidden || this.element.querySelector(":focus-visible")) return;
      this.rested = true;
      this.element.classList.add("rested");
    }

    /** The small picture of the place beneath the pointer, and when that is. */
    look(x) {
      const { current, player } = this.page;
      const { left, width } = this.place.getBoundingClientRect();
      const at = Math.max(0, Math.min(1, (x - left) / width));
      const strip = current?.store.still(current.row, "strip");
      const many = strip && current.store.pictures[current.row] - 1;
      const time = make("span.time", {}, qvideo.time(at * player.length));
      if (strip && this.peek.dataset.strip !== strip) this.peek.replaceChildren(qvideo.strip(strip, many), time);
      else if (strip) this.peek.lastChild.replaceWith(time);
      else this.peek.replaceChildren(time);
      this.peek.dataset.strip = strip || "";
      if (strip) this.peek.firstChild.style.setProperty("--at", Math.min(many - 1, Math.floor(at * many)));
      this.peek.hidden = !player.length;
      const half = this.peek.offsetWidth / 2;
      this.peek.style.left = `${Math.max(half, Math.min(width - half, at * width))}px`;
    }

    // --- what the buttons say ---

    /** Whether it plays, and where it is. */
    update() {
      const { player, queue, volume, muted, withQueue } = this.page;
      const say = (button, label, name) => {
        if (button.title === label) return;
        button.title = label;
        button.setAttribute("aria-label", label);
        if (name) button.replaceChildren(icon(name));
      };
      const press = (button, on, label, name) => {
        button.setAttribute("aria-pressed", String(on));
        say(button, label, name);
      };
      say(this.play, player.playing ? "Pause" : "Play", player.playing ? "pause" : "play");
      this.next.disabled = queue.peek() === undefined;
      press(this.shuffle, queue.shuffled, queue.shuffled ? "Shuffle is on" : "Shuffle");
      press(this.repeat, queue.repeat !== "off", { off: "Repeat", all: "Repeat all is on", one: "Repeat one is on" }[queue.repeat]);
      this.repeat.classList.toggle("one", queue.repeat === "one");
      const silent = muted || !volume;
      press(this.silence, silent, silent ? "Sound on" : "Mute", silent ? "silent" : "loud");
      this.volume.value = String(silent ? 0 : volume);
      this.volume.style.setProperty("--at", silent ? 0 : volume);
      this.speed.textContent = `${player.speed}×`;
      this.speed.setAttribute("aria-label", `Speed: ${player.speed}`);
      this.speed.classList.toggle("other", player.speed !== 1);
      press(this.coming, withQueue, withQueue ? "Hide the queue" : "Queue");
      this.shrink.hidden = this.coming.hidden = this.isFull;
      say(this.full, this.isFull ? "Leave full screen" : "Full screen", this.isFull ? "window" : "full");
      if (!player.playing && this.rested) this.wake();
      this.place.max = String(player.length || 0);
      if (this.held) return;
      this.place.value = String(player.time);
      this.times(player.time);
    }

    times(at) {
      const { length } = this.page.player;
      this.gone.textContent = qvideo.time(at);
      this.whole.textContent = qvideo.time(length);
      this.place.style.setProperty("--at", length ? Math.min(1, at / length) : 0);
      this.place.setAttribute("aria-valuetext", `${qvideo.time(at)} of ${qvideo.time(length)}`);
    }
  }

  qvideo.Screen = Screen;
})(typeof window === "undefined" ? globalThis : window);
