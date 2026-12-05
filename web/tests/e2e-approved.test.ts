// What the maintainer approved at the gates (InterfaceUpdates), kept as checks beside today's tests:
// colours, sizes, what is named where, what is left out. From disk, on a box with every kind of page.
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { buildFullBox, canRun, playwright, startCaixa } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip
vi.setConfig({ testTimeout: 240_000, hookTimeout: 120_000 })

const ORANGE = 'rgb(255, 136, 1)'  // #FF8801: counts are small, plain and orange
// The heat maps' seven blues, fewest to most (2026-12-04, the maintainer's values): lighter for fewer, darker for more, in both themes
const RAMP = ['#C3D7E6', '#B4CBDE', '#A3BBD0', '#8AA6BF', '#7191B6', '#5E81AC', '#526883'].map(hex => `rgb(${[1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)).join(', ')})`)

run('What the gates approved', () => {
  const work = mkdtempSync(join(tmpdir(), 'caixa-approved-'))
  let box: string

  beforeAll(async () => {
    const maker = await startCaixa({ work })
    try { box = await buildFullBox(maker) } finally { await maker.stop() }
  }, 300_000)
  afterAll(() => { rmSync(work, { recursive: true, force: true }) })

  const open = async (browser: any, path: string, scheme: 'light' | 'dark' = 'light') => {
    const context = await browser.newContext({ viewport: { width: 1400, height: 900 }, colorScheme: scheme })
    const page = await context.newPage()
    await page.goto(pathToFileURL(join(box, path)).href)
    return page
  }

  it('shows counts small, plain and orange in the sidebar, and white on the row chosen', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      for (const scheme of ['light', 'dark'] as const) {
        const page = await open(browser, 'index.html', scheme)
        const plain = await page.locator('.sidebar a:not(.current) .n').first().evaluate((n: HTMLElement) => {
          const s = getComputedStyle(n); return { color: s.color, size: s.fontSize, weight: s.fontWeight }
        })
        expect(plain, scheme).toEqual({ color: ORANGE, size: '11.84px', weight: '400' })
        await page.locator('.sidebar a[data-view="all"]').click()
        const chosen = await page.locator('.sidebar a.current .n').first().evaluate((n: HTMLElement) => getComputedStyle(n).color)
        expect(chosen, scheme).toBe(scheme === 'light' ? 'rgb(255, 255, 255)' : 'rgb(46, 52, 64)')  // (the colour of text on the chosen row, which orange could not be read on)
      }
    } finally { await browser.close() }
  })

  it("leaves out the dashboard's years with ten items or fewer, and says how many", async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await open(browser, 'index.html')
      const years: { year: string; items: number }[] = await page.locator('#overview .y').evaluateAll((els: HTMLElement[]) =>
        els.map(e => { const m = /^(\d{4}): ([\d,]+)/.exec(e.getAttribute('title') ?? ''); return { year: m?.[1] ?? '', items: Number((m?.[2] ?? '0').replace(/,/g, '')) } }))
      expect(years.length).toBeGreaterThan(0)
      expect(years.every(y => y.items > 10), JSON.stringify(years)).toBe(true)
      expect(await page.locator('#overview').textContent()).toMatch(/\d+ years? with 10 items or fewer (is|are) not shown/)
    } finally { await browser.close() }
  })

  it('draws the PDF page with the orange ramp, years named under the map, orange counts and an Or/And switch', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await open(browser, 'Documents/PDF/PDF.html')
      const ramp = await page.locator('.ramp i').evaluateAll((els: HTMLElement[]) => els.map(e => getComputedStyle(e).backgroundColor))
      expect(ramp).toEqual(RAMP)
      await page.emulateMedia({ colorScheme: 'dark' })  // (the same order in the dark theme)
      expect(await page.locator('.ramp i').evaluateAll((els: HTMLElement[]) => els.map(e => getComputedStyle(e).backgroundColor))).toEqual(RAMP)
      await page.emulateMedia({ colorScheme: 'light' })
      const labels: string[] = await page.locator('.heatyears span').allTextContents()
      expect(labels.length).toBeGreaterThan(0)
      expect(labels.every(l => l === '' || /^\d{4}$/.test(l))).toBe(true)
      expect(labels.filter(Boolean).every(l => Number(l) % 2 === 0)).toBe(true)  // every even year is named
      const counts = await page.locator('.pill:not([aria-pressed="true"]) .cnt').evaluateAll((els: HTMLElement[]) => els.map(e => getComputedStyle(e).color))
      expect(counts.length).toBeGreaterThan(0)
      expect(new Set(counts)).toEqual(new Set([ORANGE]))
      // Tags: the label alone, and Or by default; the switch turns it to And
      await page.getByRole('button', { name: /^Tags/ }).click()
      const switchButton = page.getByRole('switch')
      expect(await switchButton.getAttribute('aria-checked')).toBe('false')
      await switchButton.click()
      expect(await switchButton.getAttribute('aria-checked')).toBe('true')
      expect(await page.locator('.modeline').textContent()).toMatch(/Or\s*And/)
    } finally { await browser.close() }
  })

  it("draws an identity's page with one calendar by month, the months named once, and room between the chips", async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await open(browser, 'People/Ana Costa/Ana Costa.html')
      await page.locator('.years-toggles button').first().click()
      const calendar = page.locator('.week-calendar')
      await calendar.waitFor()
      const rows = calendar.locator('.rows > *')
      expect(await calendar.locator('.months').first().locator('button').count()).toBe(12)  // a box for each month
      expect((await calendar.locator('.legend').first().locator('span').allTextContents()).map(s => s.trim()).filter(Boolean))
        .toEqual(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])
      expect(await calendar.locator('.legend').count()).toBe(1)  // named once, under the boxes
      expect(await rows.count()).toBeGreaterThan(0)
      // the months are shaded in the seven blues, the busiest the most (a month's shade is its place among the months drawn)
      const shaded = await calendar.locator('.months button[data-n]').evaluateAll((els: HTMLElement[]) => els.map(e => ({ n: Number(e.getAttribute('data-n')), level: Number(e.className.replace(/\D/g, '')), colour: getComputedStyle(e).backgroundColor })))
      expect(shaded.length).toBeGreaterThan(0)
      for (const month of shaded) { expect(month.level).toBeGreaterThanOrEqual(1); expect(month.level).toBeLessThanOrEqual(7); expect(month.colour).toBe(RAMP[month.level - 1]) }
      const most = Math.max(...shaded.map(m => m.n)), fewest = Math.min(...shaded.map(m => m.n))
      expect(Math.max(...shaded.filter(m => m.n === most).map(m => m.level))).toBeGreaterThanOrEqual(Math.max(...shaded.filter(m => m.n === fewest).map(m => m.level)))
      const gap = await page.locator('.filter-row .chips').evaluate((c: HTMLElement) => getComputedStyle(c).columnGap)
      expect(gap).toBe('8px')
    } finally { await browser.close() }
  })
})
