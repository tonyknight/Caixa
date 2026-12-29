// What a video is watched on: large where it is looked at, and small in the corner everywhere else. It is one element that
// stays where it is in the page, as a video that is moved to another place would stop.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const { make, icon } = qvideo;

  class Screen {
    /** `page` does what the buttons say. */
    constructor(page) {
      this.page = page;
      const { player } = page;
      const button = (name, label, act) => make(`button.round.${name}`, { type: "button", "aria-label": label, title: label, onclick: act }, icon(name));
      this.play = button("play", "Play", () => page.toggle());
      this.previous = button("previous", "Previous", () => page.previous());
      this.next = button("next", "Next", () => page.next());
      this.close = button("close", "Stop", () => page.stop());
      this.place = make("input.slider", { type: "range", min: "0", max: "0", step: "any", value: "0", "aria-label": "Place in the video" });
      this.gone = make("span.time", {}, "0:00");
      this.whole = make("span.time", {}, "0:00");
      this.name = make("a.name");
      this.why = make("div.why-not", { role: "alert", hidden: true });
      this.film = player.film;
      this.film.tabIndex = -1;
      this.element = make("section.screen", { role: "region", "aria-label": "Player", hidden: true }, this.film, this.why,
        make("div.above", {}, this.name, this.close),
        make("div.beneath", {}, make("div.along", {}, this.gone, this.place, this.whole), make("div.buttons", {}, this.previous, this.play, this.next)));
      this.film.addEventListener("click", () => (this.large ? page.toggle() : page.look()));
      this.place.addEventListener("input", () => {
        this.held = true; // while it is moved by hand, it does not follow the video
        this.times(Number(this.place.value));
      });
      this.place.addEventListener("change", () => {
        this.held = false;
        player.seek(Number(this.place.value));
      });
    }

    /** `large`, where the video is looked at; else in the corner, when something is on. */
    put(large) {
      this.large = large;
      this.element.hidden = !this.page.player.item;
      this.element.classList.toggle("large", large);
      this.element.classList.toggle("small", !large);
    }

    /** Another video. */
    show({ store, row }) {
      this.held = false;
      this.film.setAttribute("aria-label", store.title(row));
      this.name.textContent = store.title(row);
      this.name.href = this.page.address(store, { video: store.mark(row) });
      this.fails("");
    }

    /** Say why nothing can be seen; "" when it can. */
    fails(why, ...more) {
      this.why.hidden = !why;
      this.why.replaceChildren(...(why ? [make("p", {}, why), ...more] : []));
      this.element.classList.toggle("broken", Boolean(why));
    }

    /** Whether it plays, and where it is. */
    update() {
      const { player, queue } = this.page;
      const label = player.playing ? "Pause" : "Play";
      if (this.play.title !== label) {
        this.play.title = label;
        this.play.setAttribute("aria-label", label);
        this.play.replaceChildren(icon(player.playing ? "pause" : "play"));
      }
      this.next.disabled = queue.peek() === undefined;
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
