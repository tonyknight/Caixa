// The picture and the sound: one video at a time, in one element that stays in the page as long as the page does.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const LISTENS = 0.5; // seconds that something is played until it is known whether it can be heard

  class Player {
    /** What is played is `{ src, length, gain, from, still, rare }`, `from` the second it begins at, `rare`: its sound is of a kind that
     * some browsers leave out. Told are: `ask.ended()`, that it came to its end;
     * `ask.failed(one, wanted)`, that this browser cannot play it, `wanted`: whether it should have been playing;
     * `ask.silent()`, that this one does leave it out; `ask.changed()`, that something plays, has stopped, or is at another place. */
    constructor(ask) {
      this.ask = ask;
      this.volume = 1;
      this.speed = 1;
      this.item = null; // what plays
      this.wanted = false; // whether it should be playing
      this.broken = false; // whether this browser cannot play it
      const film = (this.film = root.document.createElement("video"));
      Object.assign(film, { playsInline: true, preload: "auto", preservesPitch: true });
      for (const name of ["play", "pause", "seeked", "durationchange", "ratechange", "waiting", "playing"]) film.addEventListener(name, () => this.ask.changed());
      film.addEventListener("ended", () => {
        this.wanted = false;
        this.ask.changed();
        this.ask.ended();
      });
      film.addEventListener("error", () => film.getAttribute("src") && this.fail()); // (else it was emptied)
      film.addEventListener("timeupdate", () => this.listen());
      film.addEventListener("loadedmetadata", () => !film.videoWidth && this.fail()); // (some play the sound alone, of a picture they do not know)
    }

    /** Whether its sound is left out: the browser says nothing of it. */
    listen() {
      const { film, item } = this;
      if (!item?.rare || film.currentTime < (item.from || 0) + LISTENS) return;
      item.rare = false; // (once is enough)
      if (!(film.webkitAudioDecodedByteCount ?? film.mozHasAudio ?? true)) this.ask.silent();
    }

    get playing() {
      return Boolean(this.item) && this.wanted;
    }

    get time() {
      return this.film.currentTime || 0;
    }

    get length() {
      const { duration } = this.film;
      return Number.isFinite(duration) && duration > 0 ? duration : this.item?.length || 0;
    }

    /** Whether it is known where in it we are: not before the file begins to come. */
    get ready() {
      return Boolean(this.item) && this.film.readyState > 0;
    }

    /** Play something now. */
    play(item) {
      this.put(item, true);
      this.start();
    }

    /** Have something at hand without playing it. */
    show(item) {
      this.put(item, false);
    }

    put(item, wanted) {
      const { film } = this;
      Object.assign(this, { item, wanted, broken: false });
      film.poster = item.still || "";
      film.preload = wanted ? "auto" : "metadata";
      film.src = item.src;
      this.even();
      film.playbackRate = film.defaultPlaybackRate = this.speed;
      if (item.from) film.currentTime = item.from;
      this.ask.changed();
    }

    start() {
      const { item } = this;
      this.film.play()?.catch((error) => {
        if (error.name !== "NotAllowedError" || item !== this.item) return; // (`error` tells of a broken file)
        this.wanted = false; // the browser wants a click first
        this.ask.changed();
      });
    }

    fail() {
      const { item, wanted } = this;
      if (this.broken) return;
      Object.assign(this, { broken: true, wanted: false });
      this.film.pause();
      this.ask.changed();
      this.ask.failed(item, wanted);
    }

    pause() {
      this.wanted = false;
      this.film.pause();
      this.ask.changed();
    }

    resume() {
      if (!this.item || this.broken) return;
      this.wanted = true;
      this.start();
      this.ask.changed();
    }

    toggle() {
      if (this.wanted) this.pause();
      else this.resume();
    }

    seek(time) {
      if (!this.item || this.broken) return;
      this.film.currentTime = Math.max(0, Math.min(time, this.length ? this.length - 0.05 : time));
      this.ask.changed();
    }

    stop() {
      Object.assign(this, { item: null, wanted: false, broken: false });
      this.film.pause();
      this.film.removeAttribute("src");
      this.film.removeAttribute("poster");
      this.film.load();
      this.ask.changed();
    }

    setVolume(volume) {
      this.volume = Math.max(0, Math.min(1, volume));
      this.even();
    }

    /** The watcher's choice, and what makes it as loud as the others. */
    even() {
      this.film.volume = Math.min(1, this.volume * (this.item?.gain ?? 1));
    }

    setSpeed(speed) {
      this.speed = speed;
      this.film.playbackRate = this.film.defaultPlaybackRate = speed;
    }
  }

  qvideo.Player = Player;
})(typeof window === "undefined" ? globalThis : window);
