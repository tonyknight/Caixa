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
  let browser: any, one = '', two = ''

  beforeAll(async () => {
    one = reader(join(work, 'one'), 'small')
    two = reader(join(work, 'two'), 'small', 'hostile')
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
    expect(await page.locator('.content').innerText()).toContain('In capitals.')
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
      await page.waitForFunction((to: string) => location.hash.length > 1 && (window as any).eval('reader.shown.number !== undefined && reader.shown.vault.address(reader.shown.number)') === to, address)
      for (const link of await page.locator('.content a:not([target]), .content summary').all()) await link.click({ timeout: 500, noWaitAfter: true, force: true }).catch(() => {})
      expect(await page.evaluate(() => (window as any).ran), address).toBeUndefined()
      expect(await page.evaluate(() => document.querySelectorAll('.content :is(script, style, iframe, img, svg, form, input, object, [id], [style], [onclick])').length), address).toBe(0)
    }
    expect(page.url()).toContain('/two/Obsidian/index.html')
  }), 60_000)

  it('looks as it should', async () => {
    for (const colorScheme of ['light', 'dark'] as const) {
      await open(two + note('Everything'), page => shot(page, `obsidian-note-${colorScheme}`), { colorScheme, viewport: { width: 1200, height: 900 } })
      await open(two + '#vault=My%20Vault', page => shot(page, `obsidian-vault-${colorScheme}`), { colorScheme, viewport: { width: 1200, height: 700 } })
    }
    await open(two + note('Projects/Boat'), page => shot(page, 'obsidian-phone'), { viewport: { width: 390, height: 844 } })
  }, 30_000)
})
