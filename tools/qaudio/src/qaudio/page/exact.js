// Exact joins, and turning up: with the service, what is played goes through the browser's Web Audio (the Rules, section 11).
//
// The two players of the page (`player.js`) go on as ever, and each can be turned up as well as down. When a song is followed by the next
// one of its album, both are decoded. The first is taken over from its player, at the very sample it is at: the player goes on
// in silence, and says where we are. The next then begins at the very sample after the last.
(function (root) {
  "use strict";
  const qaudio = (root.qaudio = root.qaudio || {});
  const RATE = 44100; // samples a second, as most music has them: sound of another rate is a sample or two off at a join
  const LONGEST = 15 * 60; // seconds of a song: more would need too much memory
  const SETTLED = 1; // seconds something plays before anything is decoded: who only looks for a song keeps nothing busy
  const LEFT = 1.5; // seconds that must be left of a song to take it over
  const AHEAD = 0.15; // seconds: what is to happen at a sample is said so long before
  const FADE = 0.02;
  const REST = 3; // seconds after a pause until the sound of the computer is let go
  const HEARD = 2048; // samples that are compared
  const NEAR = 6000; // samples a player may be wrong about where it is

  /** Where in a decoded song these samples are: the place of the first of them, or -1. `guess`: about there; what is looked for is a mix of all
   * channels, as `heard` is. */
  qaudio.placeIn = (channels, heard, guess) => {
    const last = channels[0].length - heard.length;
    const mixed = (at) => channels.reduce((sum, one) => sum + one[at], 0) / channels.length;
    const loudness = heard.reduce((sum, one) => sum + Math.abs(one), 0) / heard.length;
    if (loudness < 0.001) return -1; // silence is everywhere the same
    let [best, place] = [loudness * 0.1, -1];
    for (let away = 0; away <= NEAR; away++) {
      for (const at of away ? [guess - away, guess + away] : [guess]) {
        if (at < 0 || at > last) continue;
        let wrong = 0;
        const most = best * heard.length;
        for (let k = 0; k < heard.length && wrong * 8 < most; k += 8) wrong += Math.abs(heard[k] - mixed(at + k));
        if (wrong * 8 < most) [best, place] = [(wrong * 8) / heard.length, at];
      }
      if (best < 1e-6) break;
    }
    return Math.abs(place - guess) < NEAR ? place : -1; // (at the edge it is only the best there was)
  };

  /** Whether one song is to be joined to the next. */
  const follows = (item, next) => Boolean(item?.joins && item.joins === next?.joins && item.src !== next.src && item.length < LONGEST && next.length < LONGEST);

  class Exact {
    /** `players`: the two audio elements; `changed()`: how loud they are is to be set again. */
    constructor(players, changed) {
      Object.assign(this, { players, changed, volume: 1, lines: new Map(), kept: new Map(), spoiled: new Set(), sounds: null, next: null, found: null });
    }

    /** Before something plays, best in a click: until then no browser lets it sound. The players are only connected when it does. */
    wake() {
      clearTimeout(this.rest);
      if (this.broken) return;
      try {
        this.context ??= new root.AudioContext({ sampleRate: RATE, latencyHint: "playback" });
        this.context.resume().then(() => this.connect(), () => {});
      } catch (error) {
        this.broken = true; // (then it plays as from a folder)
      }
    }

    /** Nothing plays: a computer whose sound is held does not go to sleep. */
    sleep() {
      clearTimeout(this.rest);
      this.rest = setTimeout(() => this.context?.suspend(), REST * 1000);
    }

    connect() {
      if (this.lines.size || this.broken) return;
      const { context } = this;
      this.out = context.createGain();
      this.out.connect(context.destination);
      for (const audio of this.players) {
        try {
          const source = context.createMediaElementSource(audio);
          const line = { gain: context.createGain(), heard: context.createAnalyser() };
          line.heard.fftSize = HEARD;
          source.connect(line.gain).connect(this.out);
          source.connect(line.heard);
          this.lines.set(audio, line);
        } catch (error) {
          this.broken = true;
        }
      }
      this.changed();
    }

    /** How loud a player is; false when it is not connected, and has to do that itself. */
    level(audio, item, volume) {
      this.volume = volume;
      const line = this.lines.get(audio);
      if (!line) return false;
      audio.volume = 1;
      const own = item && [this.sounds, this.next].find((one) => one?.item === item); // its sound does not come from the player
      if (own && this.context.currentTime < own.fading) return setTimeout(this.changed, 200), true;
      const loud = (item?.gain ?? 1) * volume;
      this.set(line.gain, own ? 0 : loud);
      if (own?.gain) this.set(own.gain, loud);
      return true;
    }

    set({ gain }, value) {
      const now = this.context.currentTime;
      gain.cancelScheduledValues(now);
      gain.setTargetAtTime(value, now, 0.004);
    }

    // --- what the player tells ---

    /** Look at what plays and what follows; whether it is worth looking again soon. `left`: seconds. */
    look(audio, item, following, left) {
      if (this.broken || !this.lines.has(audio) || this.context.state !== "running" || audio.playbackRate !== 1) return false;
      const joined = follows(item, following);
      if (!joined) this.forget();
      if (!joined && this.sounds?.item !== item) return this.keep([]), false;
      if (audio.currentTime < SETTLED && this.sounds?.item !== item) return false;
      this.keep(joined ? [item, following] : [item]);
      if (this.sounds?.item !== item) {
        const song = this.kept.get(item.src)?.song;
        return Boolean(song) && left > LEFT && this.takeOver(audio, item, song);
      }
      const song = joined && !this.next && this.kept.get(following.src)?.song;
      if (song && left > AHEAD) {
        this.next = this.begin(following, song, this.sounds.start + this.sounds.song.length);
        this.changed();
      }
      return false;
    }

    /** What plays now is this one: it has begun by itself, at the end of the one before. */
    went(item) {
      this.sounds = this.next?.item === item ? this.next : null;
      this.next = this.found = null;
    }

    /** What follows is another. */
    forget() {
      if (this.next) this.end(this.next, true);
      this.next = null;
    }

    /** Where in the song we are, in seconds; undefined when its player knows. */
    get time() {
      const { sounds } = this;
      if (!sounds) return undefined;
      return sounds.at ?? Math.max(0, Math.min(sounds.song.length, this.context.currentTime * RATE - sounds.start)) / RATE;
    }

    seek(time) {
      if (!this.sounds) return;
      const { item, song, at } = this.sounds;
      this.forget();
      if (at !== undefined) return void (this.sounds.at = time);
      this.end(this.sounds);
      this.sounds = this.goOn(item, song, time);
    }

    pause() {
      const { sounds, time } = this;
      this.forget();
      if (sounds && sounds.at === undefined) {
        this.end(sounds);
        this.sounds = { item: sounds.item, song: sounds.song, at: time };
      }
      this.sleep();
    }

    resume() {
      const { sounds } = this;
      if (sounds?.at !== undefined) this.sounds = this.goOn(sounds.item, sounds.song, sounds.at);
    }

    /** It played to its end, and nothing followed. */
    ended() {
      this.sounds = this.found = null;
      this.sleep();
    }

    /** Something else is played, or in another way. */
    stop() {
      this.forget();
      if (this.sounds) this.end(this.sounds);
      this.sounds = this.found = null;
    }

    // --- how it works ---

    /** Have these decoded, one after the other, and no others. */
    keep(items) {
      const wanted = new Set(items.map(({ src }) => src));
      for (const src of this.kept.keys()) if (!wanted.has(src)) this.kept.delete(src);
      for (const src of wanted) {
        if (this.kept.has(src) || this.spoiled.has(src)) continue;
        const one = { song: null };
        this.kept.set(src, one);
        this.work = (this.work ?? Promise.resolve()).then(async () => {
          if (this.kept.get(src) !== one) return;
          try {
            const answer = await root.fetch(src);
            if (!answer.ok) throw new Error(answer.status);
            one.song = await this.context.decodeAudioData(await answer.arrayBuffer());
          } catch (error) {
            this.spoiled.add(src); // (its player may know better)
          }
        });
      }
    }

    /** Let the decoded song sound in place of its player, as soon as twice the same place was found. */
    takeOver(audio, item, song) {
      const { context } = this;
      const { heard, gain } = this.lines.get(audio);
      const samples = new Float32Array(HEARD);
      const now = context.currentTime;
      heard.getFloatTimeDomainData(samples);
      if (context.currentTime !== now) return true; // it went on in the middle of this
      const channels = Array.from({ length: song.numberOfChannels }, (_, k) => song.getChannelData(k));
      const place = qaudio.placeIn(channels, samples, Math.round(audio.currentTime * RATE) - HEARD);
      if (place < 0) return false;
      const start = Math.round(now * RATE) - HEARD - place; // the sample of all time that is its first
      const sure = this.found?.item === item && Math.abs(this.found.start - start) <= 1;
      this.found = { item, start };
      if (!sure) return true;
      this.sounds = this.begin(item, song, start, Math.ceil((now + AHEAD) * RATE));
      const { fading } = this.sounds;
      gain.gain.cancelScheduledValues(now);
      gain.gain.setValueAtTime((item.gain ?? 1) * this.volume, fading - FADE);
      gain.gain.linearRampToValueAtTime(0, fading);
      return false;
    }

    /** Sound from a place in the song, now. */
    goOn(item, song, time) {
      const from = Math.ceil((this.context.currentTime + 0.01) * RATE);
      return this.begin(item, song, from - Math.round(time * RATE), from);
    }

    /** Let a song sound whose first sample is that one of all time; it is heard from `from` on, and fades in when that is in its middle. */
    begin(item, song, start, from = start) {
      const { context } = this;
      const [source, gain] = [context.createBufferSource(), context.createGain()];
      const loud = (item.gain ?? 1) * this.volume;
      const fading = from === start ? 0 : from / RATE + FADE; // until then
      source.buffer = song;
      gain.gain.setValueAtTime(from === start ? loud : 0, 0);
      if (from !== start) {
        gain.gain.setValueAtTime(0, from / RATE);
        gain.gain.linearRampToValueAtTime(loud, fading);
      }
      source.connect(gain).connect(this.out);
      source.start(from / RATE, (from - start) / RATE);
      return { item, song, start, source, gain, fading };
    }

    end({ source, gain }, unheard = false) {
      if (!source) return;
      const now = this.context.currentTime;
      if (!unheard) this.set(gain, 0);
      source.stop(unheard ? now : now + 0.03);
    }
  }

  qaudio.Exact = Exact;
})(typeof window === "undefined" ? globalThis : window);
