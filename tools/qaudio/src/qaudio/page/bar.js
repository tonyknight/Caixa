// What plays, below everything else, always.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const { make, icon } = qaudio;

  class Bar {
    /** `page` does what the buttons say. */
    constructor(page) {
      this.page = page;
      const button = (name, label, act) => make(`button.round.${name}`, { type: "button", "aria-label": label, title: label, onclick: act }, icon(name));
      this.play = button("play", "Play", () => page.toggle());
      this.previous = button("previous", "Previous", () => page.previous());
      this.next = button("next", "Next", () => page.next());
      this.shuffle = button("shuffle", "Shuffle", () => page.shuffle());
      this.repeat = button("repeat", "Repeat", () => page.repeat());
      this.silence = button("loud", "Mute", () => page.mute());
      this.back = button("back", "15 seconds back", () => page.step(-1));
      this.forward = button("forward", "30 seconds forward", () => page.step(1));
      this.speed = make("button.speed", { type: "button", title: "Speed", "aria-haspopup": "menu", onclick: () => page.askSpeed(this.speed) });
      this.coming = button("queue", "Queue", () => page.toggleQueue());
      this.place = make("input.slider", { type: "range", min: "0", max: "0", step: "any", value: "0", "aria-label": "Place in the song" });
      this.volume = make("input.slider.volume", { type: "range", min: "0", max: "1", step: "0.01", value: "1", "aria-label": "Volume" });
      this.star = make("button.round.star", { type: "button", "aria-haspopup": "menu", hidden: true, onclick: () => page.askStars(page.current.store, [page.current.row], this.star) }, icon("star"));
      this.gone = make("span.time", {}, "0:00");
      this.whole = make("span.time", {}, "0:00");
      this.cover = make("a.cover", { tabindex: "-1", "aria-hidden": "true" });
      this.name = make("div.name");
      this.by = make("div.by");
      this.element = make("footer.player", { role: "region", "aria-label": "Player" },
        make("div.what", {}, this.cover, make("div.words", {}, this.name, this.by)),
        make("div.controls", {},
          make("div.buttons", {}, this.shuffle, this.previous, this.back, this.play, this.forward, this.next, this.repeat),
          make("div.along", {}, this.gone, this.place, this.whole)),
        make("div.sides", {}, this.star, this.speed, this.silence, this.volume, this.coming));
      this.place.addEventListener("input", () => {
        this.held = true; // while it is moved by hand, it does not follow the music
        this.times(Number(this.place.value));
      });
      this.place.addEventListener("change", () => {
        this.held = false;
        page.player.seek(Number(this.place.value));
      });
      this.volume.addEventListener("input", () => page.setVolume(Number(this.volume.value)));
      this.show(null);
    }

    /** Another recording, or none. */
    show(song) {
      const { page } = this;
      this.element.classList.toggle("empty", !song);
      this.held = false;
      this.shuffle.hidden = this.repeat.hidden = page.talks;
      this.back.hidden = this.forward.hidden = !page.talks;
      this.speed.hidden = !page.speeds;
      this.previous.disabled = this.next.disabled = !song;
      this.rate();
      if (!song) {
        this.cover.replaceChildren();
        this.name.replaceChildren(make("span.quiet", {}, "Nothing is playing"));
        this.by.replaceChildren();
        return;
      }
      const { store, row } = song;
      const album = store.album[row];
      const title = store.title(row);
      this.cover.replaceChildren(qaudio.picture(store.picture(store.cover(row)), album >= 0 ? store.albums.title[album] : title));
      const link = page.address(store, { recording: store.mark(row) });
      this.cover.href = link;
      this.name.replaceChildren(make("a", { href: link, title }, title));
      this.by.replaceChildren(...page.links(store, store.who(row, store.said.centre)));
    }

    /** The stars of what plays; with the service one can give some. */
    rate() {
      const { current } = this.page;
      const { store, row } = current ?? {};
      this.star.hidden = !store?.service;
      if (this.star.hidden) return;
      const many = store.stars[row];
      this.star.title = many ? `${many} of 5 stars` : "Give stars";
      this.star.setAttribute("aria-label", many ? `Stars: ${many} of 5` : "Stars: none");
      this.star.classList.toggle("on", many > 0);
    }

    /** Whether it plays, and where it is. */
    update() {
      const { player, queue, volume, muted } = this.page;
      const label = player.playing ? "Pause" : "Play";
      if (this.play.title !== label) {
        this.play.title = label;
        this.play.setAttribute("aria-label", label);
        this.play.replaceChildren(icon(player.playing ? "pause" : "play"));
      }
      this.place.max = String(player.length || 0);
      this.place.disabled = !player.item;
      if (!this.held) {
        this.place.value = String(player.time);
        this.times(player.time);
      }
      const pressed = (button, on, name) => {
        button.setAttribute("aria-pressed", String(on));
        button.title = name;
        button.setAttribute("aria-label", name);
      };
      this.speed.textContent = `${player.speed}×`;
      this.speed.setAttribute("aria-label", `Speed: ${player.speed}`);
      this.speed.classList.toggle("other", player.speed !== 1);
      pressed(this.shuffle, queue.shuffled, queue.shuffled ? "Shuffle is on" : "Shuffle");
      pressed(this.repeat, queue.repeat !== "off", { off: "Repeat", all: "Repeat all is on", one: "Repeat one is on" }[queue.repeat]);
      this.repeat.classList.toggle("one", queue.repeat === "one");
      const silent = muted || !volume;
      if (this.silence.dataset.silent !== String(silent)) {
        this.silence.dataset.silent = String(silent);
        this.silence.replaceChildren(icon(silent ? "silent" : "loud"));
      }
      pressed(this.silence, silent, silent ? "Sound on" : "Mute");
      pressed(this.coming, this.page.withQueue, this.page.withQueue ? "Hide the queue" : "Queue");
      this.volume.value = String(muted ? 0 : volume);
      this.volume.style.setProperty("--at", muted ? 0 : volume);
    }

    times(at) {
      const { length } = this.page.player;
      this.gone.textContent = qaudio.time(at);
      this.whole.textContent = qaudio.time(length);
      this.place.style.setProperty("--at", length ? Math.min(1, at / length) : 0);
      this.place.setAttribute("aria-valuetext", `${qaudio.time(at)} of ${qaudio.time(length)}`);
    }
  }

  qaudio.Bar = Bar;
})(typeof window === "undefined" ? globalThis : window);
