// The keys of the page, and the computer's own: its media keys, and what it shows of what plays.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  /** Let the keys do what the buttons do. Whoever writes, or chooses something, keeps their keys. */
  qvideo.keys = (page) => {
    const { player } = page;
    const does = {
      " ": () => page.toggle(),
      ArrowRight: ({ shiftKey }) => (shiftKey ? page.next() : page.step(1)),
      ArrowLeft: ({ shiftKey }) => (shiftKey ? page.previous() : page.step(-1)),
      m: () => page.mute(),
      f: () => (player.item ? page.full() : false),
      s: () => page.shuffle(),
      r: () => page.repeat(),
      "<": () => page.faster(-1),
      ">": () => page.faster(1),
      q: () => page.toggleQueue(),
      "/": () => page.box.input.focus(),
      Escape: () => page.leave(),
    };
    for (const many of [0, 1, 2, 3, 4, 5]) does[many] = () => page.rate(many);
    document.addEventListener("keydown", (event) => {
      if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return;
      const at = event.target;
      if (at.closest("dialog")) return;
      if (at.closest("textarea, select, [contenteditable], input:not([type=range])") || (at.closest("input") && event.key.startsWith("Arrow"))) return;
      if (event.key === " " && at.closest("button, a")) return; // it is pressed
      const act = does[event.key.length === 1 ? event.key.toLowerCase() : event.key];
      if (!act || act(event) === false) return; // (nothing is on that it could be done to)
      event.preventDefault();
    });
    // After a click a button would keep the space key for itself.
    document.addEventListener("click", (event) => event.detail && event.target.closest("button") === document.activeElement && document.activeElement?.blur());
  };

  /** The computer's media keys, and its display: `said()` tells it that another video plays, `moved()` where it is. */
  qvideo.media = (page) => {
    const { mediaSession } = navigator;
    if (!mediaSession || !root.MediaMetadata) return { said() {}, moved() {} };
    const { player } = page;
    const does = {
      play: () => player.resume(), pause: () => player.pause(), stop: () => player.pause(),
      previoustrack: () => page.previous(), nexttrack: () => page.next(),
      seekbackward: ({ seekOffset }) => (seekOffset ? player.seek(player.time - seekOffset) : page.step(-1)), seekforward: ({ seekOffset }) => (seekOffset ? player.seek(player.time + seekOffset) : page.step(1)),
      seekto: ({ seekTime }) => player.seek(seekTime),
    };
    for (const [name, act] of Object.entries(does)) {
      try {
        mediaSession.setActionHandler(name, act);
      } catch (error) {
        // (this browser does not know that one)
      }
    }
    return {
      said() {
        const now = page.current;
        if (!now) return (mediaSession.metadata = null);
        const { store, row } = now;
        const still = store.still(row, "l");
        mediaSession.metadata = new root.MediaMetadata({
          title: store.title(row),
          artist: store.byDay ? qvideo.day(store.date[row]) : store.who(row, "artist").map((name) => store.names.name[name]).join(", "),
          artwork: still ? [{ src: new URL(still, document.baseURI).href, type: "image/jpeg" }] : [],
        });
      },
      moved() {
        mediaSession.playbackState = player.playing ? "playing" : page.current ? "paused" : "none";
        const { length, time, speed } = player;
        if (length > 0) mediaSession.setPositionState?.({ duration: length, position: Math.min(time, length), playbackRate: speed });
      },
    };
  };
})(typeof window === "undefined" ? globalThis : window);
