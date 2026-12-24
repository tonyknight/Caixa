// The small thumbnail's size, compared: how well photos keep up with scrolling at each size.
//
//   node tests/speed/thumbnails.mjs <Master Folder> 250 400 512      (see thumbnails.py)
//
// For an ordinary screen and one of twice the detail, scrolled steadily at 4 and at 12 screens a
// second: how many of the photos on the screen were still blank, and the longest pause.
import { browserOf, visit } from "../browser/open.mjs";

const [folder, ...sizes] = process.argv.slice(2);
const browser = await browserOf();
console.log("size  screen  blank at 4/s  at 12/s  longest pause  screen full after a jump");
for (const size of sizes.map(Number)) {
  for (const detail of [1, 2]) {
    const page = await visit(browser, folder, { deviceScaleFactor: detail });
    await page.waitForFunction(() => window.qfoto?.gallery);
    const found = await page.evaluate(async (size) => {
      const { grid, store } = qfoto.gallery;
      if (size !== grid.said.small) {
        grid.said.small = size;
        grid.thumbnail = (row, which) => `.qfoto/thumbs/${which === "small" ? `small-${size}` : which}/${qfoto.address(store.path(row))}.jpg`;
      }
      const frame = () => new Promise(requestAnimationFrame);
      const seen = () => [...grid.drawn.values()].filter((p) => {
        const top = p.top + grid.offset - grid.y;
        return top + p.offsetHeight > 0 && top < grid.high;
      });
      let longest = 0;
      const steady = async (screens, from) => {
        grid.scrollTo(grid.layout.total * from);
        await new Promise((done) => setTimeout(done, 700));
        let blank = 0, all = 0, last = await frame();
        for (let k = 0; k < 150; k++) {
          grid.scroller.scrollTop += (grid.high * screens) / 60;
          const now = await frame();
          longest = Math.max(longest, now - last);
          last = now;
          if (k > 20 && k % 5 === 0) for (const p of seen()) (all += 1), (blank += !p.classList.contains("here"));
        }
        return (100 * blank) / all;
      };
      const slow = await steady(4, 0.2);
      const quick = await steady(12, 0.5);
      const took = [];
      for (const part of [0.83, 0.31, 0.62]) {
        const from = performance.now();
        grid.scrollTo(grid.layout.total * part);
        while (!seen().every((p) => p.classList.contains("here"))) await frame();
        took.push(performance.now() - from);
      }
      return [slow, quick, longest, took.sort((a, b) => a - b)[1]];
    }, size);
    const [slow, quick, longest, full] = found.map((n) => n.toFixed(0));
    console.log(`${String(size).padEnd(6)}${`×${detail}`.padEnd(8)}${`${slow}%`.padEnd(14)}${`${quick}%`.padEnd(9)}${`${longest} ms`.padEnd(15)}${full} ms`);
    await page.context().close();
  }
}
await browser.close();
