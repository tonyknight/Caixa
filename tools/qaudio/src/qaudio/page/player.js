// The sound. Two players take turns: while one plays, the other makes the next song ready, and is
// started a hair before the first has ended, so that no silence is heard between them (D32).
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const LEAD = 0.012; // seconds: how long a player that is ready needs until it is heard
  const SURE = 0.2; // seconds a browser may be wrong about how long a song is
  const now = () => root.performance.now() / 1000;

  class Player {
    /** What is played is `{ src, length, gain, from }`, `from` the second it begins at. `ask.next()` says what follows, or nothing. Told are:
     * `ask.went(one)`, that it has begun by itself; `ask.ended()`, that nothing followed;
     * `ask.failed(one)`, that something could not be played; `ask.changed()`, that something plays, has
     * stopped, or is at another place. */
    constructor(ask) {
      this.ask = ask;
      this.volume = 1;
      this.speed = 1;
      this.item = null; // what plays
      this.following = null; // what is ready
      this.wanted = false; // whether it should be playing
      this.pair = [0, 1].map(() => {
        const audio = new root.Audio();
        audio.preload = "auto";
        audio.preservesPitch = true; // (at another speed)
        for (const name of ["play", "pause", "seeked", "durationchange", "ratechange", "waiting", "playing"]) audio.addEventListener(name, () => this.said(audio, name));
        audio.addEventListener("ended", () => this.ended(audio));
        audio.addEventListener("error", () => this.broken(audio));
        return audio;
      });
    }

    get audio() {
      return this.pair[0];
    }

    get playing() {
      return Boolean(this.item) && this.wanted;
    }

    get time() {
      return this.audio.currentTime || 0;
    }

    get length() {
      const { duration } = this.audio;
      return Number.isFinite(duration) && duration > 0 ? duration : this.item?.length || 0;
    }

    // --- what one does with it ---

    /** Whether it is known where in it we are: not before the file begins to come. */
    get ready() {
      return Boolean(this.item) && this.audio.readyState > 0;
    }

    /** Play something now. */
    play(item) {
      const { audio } = this;
      this.wake();
      this.forget();
      this.item = item;
      this.wanted = true;
      this.put(audio, item);
      this.start(audio);
      this.ask.changed();
    }

    /** Have something at hand without playing it, as when the page is opened again. */
    show(item) {
      this.forget();
      this.item = item;
      this.wanted = false;
      this.audio.preload = "metadata";
      this.put(this.audio, item);
      this.audio.preload = "auto";
      this.ask.changed();
    }

    pause() {
      this.wanted = false;
      for (const audio of this.pair) audio.pause();
      this.ask.changed();
    }

    resume() {
      if (!this.item) return;
      this.wake();
      this.wanted = true;
      this.start(this.audio);
      this.ask.changed();
    }

    toggle() {
      if (this.wanted) this.pause();
      else this.resume();
    }

    seek(time) {
      if (!this.item) return;
      this.audio.currentTime = Math.max(0, Math.min(time, this.length ? this.length - 0.05 : time));
      this.watch();
      this.ask.changed();
    }

    stop() {
      this.pause();
      this.forget();
      this.item = null;
      this.audio.removeAttribute("src");
      this.audio.load();
      this.ask.changed();
    }

    setVolume(volume) {
      this.volume = Math.max(0, Math.min(1, volume));
      this.even();
    }

    /** How loud each one is: the listener's choice, and what makes it as loud as the others. */
    even() {
      const [now, next] = this.pair;
      now.volume = Math.min(1, this.volume * (this.item?.gain ?? 1));
      if (this.following) next.volume = Math.min(1, this.volume * (this.following.gain ?? 1));
    }

    setSpeed(speed) {
      this.speed = speed;
      for (const audio of this.pair) audio.playbackRate = audio.defaultPlaybackRate = speed;
      this.watch();
    }

    /** What follows is another now: the queue was changed. */
    changed() {
      const next = this.item && this.ask.next();
      if (next?.src === this.following?.src && next?.from === this.following?.from) return;
      this.forget();
      this.watch();
    }

    // --- how it works ---

    /** Some browsers let only a player that was touched by a click play later without one. */
    wake() {
      if (this.woken) return;
      this.woken = true;
      this.pair[1].load();
    }

    put(audio, item) {
      audio.src = item.src;
      audio.volume = Math.min(1, this.volume * (item.gain ?? 1));
      audio.playbackRate = audio.defaultPlaybackRate = this.speed;
      audio.load();
      if (item.from) audio.currentTime = item.from;
    }

    start(audio) {
      const item = this.item;
      audio.play()?.catch((error) => {
        if (error.name !== "NotAllowedError" || item !== this.item) return; // (`error` tells of a broken file)
        this.wanted = false; // the browser wants a click first
        this.ask.changed();
      });
      this.watch();
    }

    forget() {
      clearTimeout(this.timer);
      if (!this.following) return;
      this.following = null;
      this.pair[1].pause();
      this.pair[1].removeAttribute("src");
      this.pair[1].load();
    }

    /** Look at how much is left, and look again when it matters. */
    watch() {
      clearTimeout(this.timer);
      if (!this.item || !this.wanted) return;
      const { audio } = this;
      const left = (this.length - audio.currentTime) / this.speed;
      if (!Number.isFinite(audio.duration) || audio.paused || audio.readyState < 3 || audio.seeking) {
        this.timer = setTimeout(() => this.watch(), 100);
        return;
      }
      this.prepare();
      if (left > 0.06) this.timer = setTimeout(() => this.watch(), Math.min(1000, (left - 0.05) * 1000));
      else this.turn(left);
    }

    /** Make what follows ready. */
    prepare() {
      const [, other] = this.pair;
      if (this.following || (!other.paused && !other.ended)) return; // (its last hundredth of a second is still heard)
      const next = this.ask.next();
      if (!next) return;
      this.following = next;
      this.put(this.pair[1], next);
    }

    /** The end is near: start the other one just before it. */
    turn(left) {
      if (!this.following || this.pair[1].readyState < 3) return; // `ended` will say it
      // Of some files browsers only guess the length. Such a one is let to end by itself.
      if (this.item.length && Math.abs(this.item.length - this.length) > SURE) return;
      const when = now() + left - LEAD;
      while (now() < when); // (a few hundredths of a second: no timer is as exact)
      this.swap();
    }

    swap() {
      const [before, after] = this.pair;
      this.pair = [after, before];
      this.item = this.following;
      this.following = null;
      this.ask.went(this.item);
      if (after.error) return this.broken(after);
      this.start(after);
      this.ask.changed();
    }

    ended(audio) {
      if (audio !== this.audio || !this.item) return; // the one before, whose follower plays already
      if (!this.following) this.prepare();
      if (this.following) return this.swap();
      this.wanted = false;
      this.ask.changed();
      this.ask.ended();
    }

    broken(audio) {
      if (!audio.getAttribute("src")) return; // it was emptied
      if (audio !== this.audio) return; // it is told of when it is its turn
      const [item, wanted] = [this.item, this.wanted];
      this.wanted = false;
      this.ask.changed();
      this.ask.failed(item, wanted);
    }

    said(audio) {
      if (audio !== this.audio) return;
      this.watch();
      this.ask.changed();
    }
  }

  qaudio.Player = Player;
})(typeof window === "undefined" ? globalThis : window);
