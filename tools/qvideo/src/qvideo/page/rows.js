// Any number of lines of the same height, of which only those near the screen are in the page. Several
// such blocks stand in one scrolling page, one beneath another.
(function (root) {
  "use strict";
  const qvideo = (root.qvideo = root.qvideo || {});
  const BEYOND = 0.5; // screens drawn above and below what is seen

  class Rows {
    /** `draw(k)` makes the k-th line. `about`: what the block says of itself, as for `make`. */
    constructor(scroller, { count, height, draw, about }) {
      Object.assign(this, { scroller, count, height, draw });
      this.drawn = new Map(); // a line's place -> its element, without a gap between them
      this.element = qvideo.make("div.rows", about);
      this.element.style.height = `${count * height}px`;
    }

    /** Where the screen is, in lines: `[first, last)`. Asked before anything in the page is changed. */
    measure() {
      const { top, height } = this.scroller.getBoundingClientRect();
      const above = top - this.element.getBoundingClientRect().top;
      const within = (line) => Math.max(0, Math.min(this.count, line));
      this.range = [within(Math.floor((above - BEYOND * height) / this.height)), within(Math.ceil((above + (1 + BEYOND) * height) / this.height))];
    }

    /** Put in the page what is near the screen, and take out what is not. */
    place() {
      const { drawn, element } = this;
      const [from, to] = this.range;
      for (const [line, one] of drawn) {
        if (line >= from && line < to) continue;
        one.remove();
        drawn.delete(line);
      }
      const put = (line, how) => {
        const one = this.draw(line);
        one.style.top = `${line * this.height}px`;
        drawn.set(line, one);
        element[how](one);
      };
      const first = drawn.size ? Math.min(...drawn.keys()) : to;
      for (let line = first - 1; line >= from; line--) put(line, "prepend");
      for (let line = first; line < to; line++) if (!drawn.has(line)) put(line, "append");
    }

    /** Draw the lines anew, as they are now. */
    again() {
      for (const one of this.drawn.values()) one.remove();
      this.drawn.clear();
      this.place();
    }

    /** A line is held with the mouse. Once it is moved, show where it goes; `moved(from, to)` is told at the end. `lift()`: it can be
     * taken away from here too, as with `qvideo.carry`. Escape gives it up. */
    hold(event, from, moved, lift) {
      if (event.button || event.pointerType === "touch") return;
      const mark = qvideo.make("div.drop");
      let to = from;
      let [begun, load, away] = [false];
      const move = (now) => {
        if (!begun) {
          const [across, down] = [now.clientX - event.clientX, now.clientY - event.clientY];
          if ((lift ? Math.hypot(across, down) : Math.abs(down)) < 6) return;
          load = lift?.();
          if (!load && !moved) return stop();
          begun = true;
        }
        if (!now.buttons) return end(now); // (it was let go where nobody saw it)
        away = load?.move(now);
        if (away) mark.remove();
        if (away || !moved) return;
        const { clientY } = now;
        if (!mark.isConnected) this.element.append(mark);
        to = Math.max(0, Math.min(this.count, Math.round((clientY - this.element.getBoundingClientRect().top) / this.height)));
        mark.style.top = `${to * this.height}px`;
        const { top, bottom } = this.scroller.getBoundingClientRect();
        if (clientY < top + 30) this.scroller.scrollTop -= 12;
        else if (clientY > bottom - 30) this.scroller.scrollTop += 12;
      };
      const none = (event) => (event.preventDefault(), event.stopPropagation());
      const noClick = () => {
        document.addEventListener("click", none, { capture: true, once: true }); // (that of letting it go is none)
        setTimeout(() => document.removeEventListener("click", none, { capture: true }));
      };
      const end = ({ type }) => {
        stop();
        if (!begun) return;
        mark.remove();
        if (type === "keydown") document.addEventListener("pointerup", noClick, { once: true });
        else noClick();
        load?.end(type === "pointerup");
        if (type === "pointerup" && moved && !away && to !== from && to !== from + 1) moved(from, to > from ? to - 1 : to);
      };
      const key = (event) => event.key === "Escape" && begun && (none(event), end(event));
      const listens = [["pointermove", move], ["pointerup", end], ["pointercancel", end], ["keydown", key], ["dragstart", none]]; // (a link or a picture is not dragged by itself)
      const stop = () => listens.forEach(([name, act]) => document.removeEventListener(name, act, { capture: true }));
      for (const [name, act] of listens) document.addEventListener(name, act, { capture: true });
    }

    /** Scroll until a line is the first one that is seen, beneath what covers the top. */
    jump(line, beneath = 0) {
      this.scroller.scrollTop += this.element.getBoundingClientRect().top + line * this.height - this.scroller.getBoundingClientRect().top - beneath;
      this.measure();
      this.place();
    }

    /** Scroll, if need be, until a line can be seen whole. `beneath`: pixels at the top that cover lines. */
    reveal(line, beneath = 0) {
      const screen = this.scroller.getBoundingClientRect();
      const top = this.element.getBoundingClientRect().top + line * this.height - screen.top;
      if (top < beneath) this.scroller.scrollTop += top - beneath;
      else if (top + this.height > screen.height) this.scroller.scrollTop += top + this.height - screen.height;
      this.measure();
      this.place();
    }
  }

  qvideo.Rows = Rows;
})(typeof window === "undefined" ? globalThis : window);
