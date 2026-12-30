// The reader of the notes, in a real browser, opened from the folder with nothing running (Istanbul/Obsidian, R4, R5).
import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { playwright, repository, shot } from './e2e-support.ts'

const run = playwright() ? describe : describe.skip

/** Make the reader of some made-up vaults, without a box. */
function reader(at: string, ...kinds: string[]): string {
  execFileSync('python', ['tests/fixtures/note_reader.py', at, ...kinds], { cwd: repository, env: { ...process.env, PYTHONPATH: repository } })
  return `${pathToFileURL(join(at, 'Obsidian', 'index.html')).href}`
}

run('the notes, from the folder', () => {
  const work = mkdtempSync(join(tmpdir(), 'caixa-notes-'))
  let browser: any, one = '', two = '', nested = ''

  beforeAll(async () => {
    one = reader(join(work, 'one'), 'small')
    two = reader(join(work, 'two'), 'small', 'hostile')
    nested = reader(join(work, 'nested'), 'nested')
    browser = await playwright()!.chromium.launch()
  }, 60_000)
  afterAll(async () => { await browser?.close(); rmSync(work, { recursive: true, force: true }) })

  /** Open the page, and note everything the browser refuses, cannot do, or asks for outside the folder. */
  async function open(address: string, work: (page: any) => Promise<void>, look: object = {}) {
    const context = await browser.newContext(look)
    try {
      const page = await context.newPage()
      page.setDefaultTimeout(5_000)
      const wrong: string[] = []
      page.on('pageerror', (error: Error) => wrong.push(String(error)))
      page.on('console', (message: any) => { if (message.type() === 'error') wrong.push(message.text()) })
      page.on('dialog', (dialog: any) => { wrong.push(`dialog ${dialog.message()}`); void dialog.dismiss() })
      context.on('request', (request: any) => { if (!request.url().startsWith('file:')) wrong.push(request.url()) })
      await page.goto(address)
      await page.locator('.middle > *').first().waitFor()
      await work(page)
      expect(wrong).toEqual([])
    } finally {
      await context.close()
    }
  }
  const note = (name: string, at = '') => `#vault=My%20Vault&note=${encodeURI(name)}${at && `&at=${at}`}`
  const title = (page: any) => page.locator('.middle .title').textContent()

  it('opens the only vault, its folders, and a note', () => open(one, async page => {
    expect(await page.title()).toBe('My Vault')
    expect(await page.locator('.side .vaults').count()).toBe(0)
    await page.getByRole('button', { name: 'Projects' }).click()
    await page.locator('.side').getByRole('link', { name: 'Boat', exact: true }).click()
    await page.locator('.middle .title').waitFor()
    expect(await title(page)).toBe('Boat')
    expect(await page.locator('.said').innerText()).toMatch(/21 August 2020\s+#boat\s+#lake\/house/)
    expect(await page.locator('.content').innerText()).toContain('boat.jpg (not in the box)')
    await page.getByRole('button', { name: 'Projects' }).click()
    expect(await page.locator('.side').getByRole('link', { name: 'Boat', exact: true }).isVisible()).toBe(false)
  }))

  it('follows links by click and by key, to a heading of another note, and comes back to where one was', () => open(one + note('Everything'), async page => {
    const link = page.locator('.content a.to', { hasText: 'projects/boat > costs > 2020' })
    await link.scrollIntoViewIfNeeded()
    await page.waitForTimeout(150)
    const before = await page.evaluate(() => scrollY)
    expect(before).toBeGreaterThan(50)
    await link.click()
    await page.waitForFunction(() => document.querySelector('.found')?.textContent === '2020')
    expect(await title(page)).toBe('Boat')
    expect(await page.locator('.side [aria-current=page]').innerText()).toBe('Boat')
    await page.goBack()
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Everything')
    expect(Math.abs(await page.evaluate(() => scrollY) - before)).toBeLessThan(3)
    await page.locator('.content a.to', { hasText: 'laws too' }).focus()
    await page.keyboard.press('Enter')
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Three laws')
  }, { viewport: { width: 1000, height: 500 } }))

  it('says what leads nowhere, and opens the internet in a window of its own', () => open(one + note('Everything'), async page => {
    expect(await page.locator('.unwritten').allInnerTexts()).toEqual(['/Boat', 'The boat'])
    expect(await page.locator('.absent').allInnerTexts()).toEqual(['a boat (not in the box)', 'Contract.pdf (not in the box)', 'Plan.canvas (not in the box)'])
    const out = page.locator('a.out')
    expect(await out.evaluateAll((all: HTMLAnchorElement[]) => all.map(a => [a.href, a.target, a.rel]))).toEqual([
      ['https://example.org/', '_blank', 'noopener noreferrer'], ['https://example.org/boat.jpg', '_blank', 'noopener noreferrer'],
    ])
    await page.locator('sup a').first().click()
    await page.waitForFunction(() => document.querySelector('.found')?.textContent?.startsWith('The first.'))
    await page.locator('.callout summary').click()
    expect(await page.locator('.callout .callout').innerText()).toContain('Inside.')
  }))

  it('shows a tightly named note, one that could not be read, and a drawing', () => open(one + note('Archive/LOUD'), async page => {
    expect(await page.locator('.note > .content').innerText()).toMatch(/In capitals\.\s+Three laws\s+One/)
    await page.goto(one + note('Broken'))
    await page.locator('.content pre').waitFor()
    expect(await page.locator('.content').innerText()).toContain('title: [never closed')
    await page.goto(one + note('drawing.EXCALIDRAW'))
    await page.locator('.content .absent').waitFor()
    expect(await page.locator('.content').innerText()).toMatch(/A drawing, made with a plugin\s+A plan of it\.$/)
    await page.goto(one + note('Nowhere'))
    await page.getByText('Nowhere is not in My Vault.').waitFor()
  }))

  it('lists the vaults when there are several, and leads back to the box', () => open(two, async page => {
    expect(await page.locator('.cards a').allInnerTexts()).toEqual(['My Vault\n17 notes', 'Hostile\n20 notes'])
    await page.locator('.cards a').first().click()
    await page.locator('.rows a').first().waitFor()
    expect(await page.locator('.side .vaults [aria-current]').innerText()).toMatch(/^My Vault/)
    await page.locator('.side .back').click()
    await page.getByRole('heading', { name: 'The box' }).waitFor()
  }))

  it('runs nothing of what hostile notes say, and asks nobody for anything', () => open(two, async page => {
    await page.goto(two + '#vault=Hostile')
    await page.locator('.rows a').first().waitFor()
    const addresses: string[] = await page.evaluate(() => (window as any).eval('reader.shown.vault.notes.map((_, n) => reader.shown.vault.address(n))'))
    expect(addresses.length).toBe(20)
    for (const address of addresses) {
      await page.evaluate((to: string) => { location.hash = to }, address)
      await expect.poll(() => page.evaluate(() => (window as any).eval('reader.shown.number !== undefined && reader.shown.vault.address(reader.shown.number)'))).toBe(address)
      for (const link of await page.locator('.middle a:not([target]), .content summary').all()) await link.click({ timeout: 500, noWaitAfter: true, force: true }).catch(() => {})
      expect(await page.evaluate(() => (window as any).ran), address).toBeUndefined()
      expect(await page.evaluate(() => [...document.querySelectorAll('.middle :is(script, style, iframe, img, svg, form, input, object, [id], [style], [onclick])')].filter(one => !one.closest('.katex, .diagram')).length), address).toBe(0)
    }
    expect(page.url()).toContain('/two/Obsidian/index.html')
  }), 60_000)

  const inside = (name: string) => `#vault=Nested&note=${encodeURI(name)}`

  it('shows notes in notes, three deep, and none in itself', () => open(nested + inside('One'), async page => {
    const words = async () => (await page.locator('.middle > .note > .content').innerText()).split(/\s*\n\s*/)
    expect(await words()).toEqual(['First.', 'Two', 'Second.', 'Three', 'Third.', 'Four', 'Fourth.', 'Five'])
    expect(await page.locator('.embed').count()).toBe(3)
    await page.locator('.embed .embed .embed .content a').click()
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Five')
    await page.goto(nested + inside('Self'))
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Self')
    expect(await words()).toEqual(['Self Part', 'Part', 'Five', 'Fifth.'])
    await page.locator('.embed .from a').click()
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Five')
    await page.goBack()
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Self')
  }))

  it('shows a part of a note: a block, or a heading with what is under it', () => open(nested + inside('Parts'), async page => {
    const shown = page.locator('.embed')
    expect(await shown.count()).toBe(4)
    expect(await shown.nth(0).innerText()).toMatch(/^Whole\s+second$/)
    expect(await shown.nth(0).locator('ol').evaluate((list: HTMLOListElement) => list.start)).toBe(4)
    expect((await shown.nth(1).innerText()).split(/\s*\n\s*/)).toEqual(['Whole \u203a Middle', 'Middle', 'In the middle.1 See Last.', 'Under it', 'Under.'])
    expect(await shown.nth(2).innerText()).toMatch(/^Whole\s+Top\.1$/)
    expect(await shown.nth(3).innerText()).toContain('The end.') // (a place that is not there: the whole note)
    expect(await page.locator('.content > p > .embed').count()).toBe(1)
    // A heading of the same name is the note's own, and not that of the note shown in it.
    await page.goto(nested + inside('Parts') + '&at=h0')
    await page.waitForFunction(() => document.querySelector('.found'))
    expect(await page.locator('.found').evaluate((one: Element) => !one.closest('.embed') && one.textContent)).toBe('Middle')
    // A footnote that is not in the part leads to the note itself, and one that is there, there.
    await page.locator('.embed').nth(3).locator('sup a').first().click()
    await page.waitForFunction(() => document.querySelector('.embed .found')?.textContent?.startsWith('The foot.'))
    await page.locator('.embed').nth(2).locator('sup a').click()
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Whole' && document.querySelector('.found')?.textContent?.startsWith('The foot.'))
  }))

  it('says beside a note what links to it, with the line, and its properties and dates', () => open(one + note('People/Ana Cruz'), async page => {
    const beside = page.locator('.beside')
    expect(await beside.locator('h2').allInnerTexts()).toEqual(['Linked from 2', 'Properties', 'Dates'])
    expect((await beside.locator('.back li').allInnerTexts()).map((said: string) => said.replace(/\s+/g, ' ').trim())).toEqual([
      'Boat Projects owner: Ana Cruz', 'Lake Trips We took Projects/Boat out, with Mum and Rui Prado.',
    ])
    expect(await beside.locator('.back mark').allInnerTexts()).toEqual(['Ana Cruz', 'Mum'])
    expect(await beside.innerText()).toMatch(/aliases\s+Mum[^]*Written\s+\d+ \w+ \d{4} by the date of its file/)
    await beside.getByRole('link', { name: /^Boat/ }).click()
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Boat')
    expect(await beside.locator('h2').first().innerText()).toBe('On this page')
    await beside.locator('dd a', { hasText: 'the lake' }).click()
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Lake')
    expect(await page.locator('.embed').innerText()).toMatch(/Boat \u203a Costs[^]*Paint[^]*Rope$/)
    await page.goto(one + note('Projects/Boat'))
    await beside.getByRole('link', { name: 'Sails' }).click()
    await page.waitForFunction(() => document.querySelector('.found')?.textContent === 'Sails')
    await page.goto(one + note('Everything'))
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Everything')
    expect(await beside.innerText()).toMatch(/done\s+yes\s+last\s+\u2013\s+sure\s+yes/)
  }))

  it('lists the first of many notes that link here, and the others when asked', () => open(nested + inside('Five'), async page => {
    expect(await page.locator('.beside h2').first().innerText()).toBe('Linked from 132')
    expect(await page.locator('.back a').count()).toBe(50)
    await page.getByRole('button', { name: '82 more' }).click()
    expect(await page.locator('.back a').count()).toBe(100)
    expect(await page.evaluate(() => document.activeElement?.closest('li') === document.querySelectorAll('.back li')[50])).toBe(true)
  }))

  it('has the folders folded away on a phone, and nothing wider than it', () => open(one + note('Projects/Boat'), async page => {
    expect(await page.locator('.tree').isVisible()).toBe(false)
    const fold = page.getByRole('button', { name: 'Folders' })
    await fold.click()
    expect(await fold.getAttribute('aria-expanded')).toBe('true')
    await page.locator('.side').getByRole('button', { name: 'Trips' }).click()
    await page.locator('.side').getByRole('link', { name: 'Lake' }).click()
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Lake')
    expect(await page.locator('.tree').isVisible()).toBe(false)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
    const under = await page.evaluate(() => document.querySelector('.beside')!.getBoundingClientRect().top - document.querySelector('.note')!.getBoundingClientRect().bottom)
    expect(under).toBeGreaterThan(0)
  }, { viewport: { width: 390, height: 844 } }))

  it('draws formulas and diagrams, and loads what draws them only for a note that has some', () => open(one + note('Three laws'), async page => {
    const has = () => page.evaluate(() => ['katex', 'mermaid'].filter(name => name in window))
    expect(await has()).toEqual([])
    await page.goto(one + note('Everything'))
    await page.locator('.diagram svg').waitFor()
    expect(await has()).toEqual(['katex', 'mermaid'])
    expect(await page.locator('.math.drawn').count()).toBe(2)
    expect(await page.locator('span.math .katex-mathml annotation').textContent()).toBe('e^{i\\pi} = -1')
    expect(await page.locator('div.math .katex-display').count()).toBe(1)
    expect(await page.locator('.diagram').innerText()).toMatch(/Boat\s+Lake/)
    expect(await page.locator('pre').allInnerTexts()).toEqual(['LIST FROM #boat\n'])
    expect(await page.evaluate(() => document.fonts.ready.then(() => [...document.fonts].some(font => font.family.startsWith('KaTeX') && font.status === 'loaded')))).toBe(true)
    expect(await page.locator('body > *').evaluateAll((all: Element[]) => all.map(one => one.className || one.tagName))).toEqual(['NOSCRIPT', 'page', ...Array(7).fill('SCRIPT')])
    const fill = () => page.locator('.diagram .node rect').first().evaluate((one: Element) => getComputedStyle(one).fill)
    const day = await fill()
    await page.emulateMedia({ colorScheme: 'dark' })
    await page.waitForFunction((was: string) => { const one = document.querySelector('.diagram .node rect'); return one && getComputedStyle(one).fill !== was }, day)
  }))

  it('shows as its text what cannot be drawn, and draws in a note that is shown in another', () => open(nested + inside('Figures'), async page => {
    await page.locator('.diagram svg').first().waitFor()
    expect(await page.locator('.note > .content > p > .math:not(.drawn)').innerText()).toBe('\\frac{1')
    expect(await page.locator('.note > .content > pre').innerText()).toContain('graph nonsense')
    expect(await page.locator('.embed .diagram svg').count()).toBe(1)
    expect(await page.locator('.embed .math.drawn').count()).toBe(1)
    expect(await page.locator('.diagram').count()).toBe(2)
  }))

  it('draws what is hostile without running, loading or leading anywhere', () => open(two + '#vault=Hostile&note=Diagram', async page => {
    await page.locator('.diagram svg').nth(1).waitFor()
    const wrong = () => page.evaluate(() => [...document.querySelectorAll('.diagram *, .katex, .katex *')].flatMap(one => [...one.attributes]
      .filter(({ name, value }) => /^on|^src|^action/i.test(name) || (/href$/i.test(name) && !value.startsWith('#')) || /attacker/.test(value)).map(({ name, value }) => `${name}=${value}`))
      .concat([...document.querySelectorAll('.diagram style')].filter(one => /@import|attacker/.test(one.textContent!)).map(() => 'style')))
    expect(await wrong()).toEqual([])
    expect(await page.locator('.diagram :is(script, img, image, iframe, a[href])').count()).toBe(0)
    for (const node of await page.locator('.diagram .node').all()) await node.click({ force: true })
    expect(await page.evaluate(() => (window as any).ran)).toBeUndefined()
    await page.goto(two + '#vault=Hostile&note=Formula')
    await page.locator('.math.drawn').first().waitFor()
    expect(await wrong()).toEqual([])
    expect(await page.locator('.katex :is(a, img)').count()).toBe(0)
    expect(await page.evaluate(() => (window as any).ran)).toBeUndefined()
  }))

  it('looks as it should', async () => {
    for (const colorScheme of ['light', 'dark'] as const) {
      await open(two + note('Everything'), async page => { await page.locator('.diagram svg').waitFor(); await page.locator('.math').first().scrollIntoViewIfNeeded(); await shot(page, `obsidian-note-${colorScheme}`) }, { colorScheme, viewport: { width: 1200, height: 900 } })
      await open(two + note('Trips/Lake'), page => shot(page, `obsidian-lake-${colorScheme}`), { colorScheme, viewport: { width: 1300, height: 800 } })
      await open(two + '#vault=My%20Vault', page => shot(page, `obsidian-vault-${colorScheme}`), { colorScheme, viewport: { width: 1200, height: 700 } })
    }
    await open(two + note('Projects/Boat'), page => shot(page, 'obsidian-phone'), { viewport: { width: 390, height: 844 } })
  }, 30_000)
})
