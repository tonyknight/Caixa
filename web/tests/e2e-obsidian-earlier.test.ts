// Earlier versions of a note, in the reader as Caixa hands it out (Istanbul/Obsidian, D38, R13).
import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { openNotes } from './e2e-obsidian-support.ts'
import { canRun, playwright, repository, shot, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('notes as they were', () => {
  const work = mkdtempSync(join(tmpdir(), 'caixa-earlier-notes-'))
  let browser: any, caixa: Running, address = ''
  beforeAll(async () => {
    execFileSync('python', ['tests/fixtures/note_box.py', work], { cwd: repository, env: { ...process.env, PYTHONPATH: repository } })
    caixa = await startCaixa({ args: ['--read-only', '--box', join(work, 'box')] })
    address = `${caixa.base}/box/Obsidian/index.html`
    browser = await playwright()!.chromium.launch()
  }, 90_000)
  afterAll(async () => { await browser?.close(); await caixa?.stop(); rmSync(work, { recursive: true, force: true }) })
  const boat = '#vault=My%20Vault&note=Projects/Boat'
  const versions = (page: any) => page.locator('.beside section', { hasText: 'Versions' })

  it('lists the days, and shows the note as it was on each', () => openNotes(browser, address + boat, async page => {
    expect(await versions(page).locator('h2').innerText()).toBe('Versions 2')
    await versions(page).getByRole('button', { name: 'Show the days' }).click()
    await versions(page).locator('a').first().waitFor()
    expect(await versions(page).locator('a').allInnerTexts()).toEqual(['24 August 2020 as it is now', '1 May 2019 as Boat'])
    expect(await page.evaluate(() => document.activeElement!.textContent)).toBe('24 August 2020 as it is now')
    const now = await page.locator('.content').innerText()
    await versions(page).getByRole('link', { name: '1 May 2019' }).click()
    await page.getByText('As it was on 1 May 2019').waitFor()
    expect(await page.locator('.content').innerText()).not.toBe(now)
    await versions(page).locator('a[aria-current]', { hasText: '1 May 2019' }).waitFor()
    await shot(page, 'obsidian-earlier')
    await page.reload()
    await page.getByText('As it was on 1 May 2019').waitFor()
    await page.getByRole('link', { name: 'As it is now', exact: true }).click()
    await page.getByText('As it was on 1 May 2019').waitFor({ state: 'detached' })
    expect(await page.locator('.content').innerText()).toBe(now)
    await page.goto(address + boat + '&on=2019-05-09')
    await page.getByText('Projects/Boat did not change on 2019-05-09.').waitFor()
    await page.getByRole('link', { name: 'The note as it is now' }).click()
    await page.locator('.note').waitFor()
  }, { viewport: { width: 1300, height: 800 } }, caixa.base))

  it('draws formulas and diagrams, finds, and shows the lists when it is handed out', () => openNotes(browser, address + '#vault=My%20Vault&note=Everything', async page => {
    await page.locator('.diagram svg').waitFor()
    expect(await page.locator('.math.drawn').count()).toBe(2)
    await page.locator('.find input').fill('summer')
    await expect.poll(() => page.locator('.results strong').allInnerTexts()).toContain('Boat')
    await page.locator('.side [data-list=calendar]').click()
    await page.locator('.months').waitFor()
  }, {}, caixa.base))

  it('says what is needed when Caixa is not running', () => openNotes(browser, pathToFileURL(join(work, 'box/Obsidian/index.html')).href + boat, async page => {
    expect(await versions(page).innerText()).toMatch(/They can be read when Caixa is running\./)
    await page.goto(pathToFileURL(join(work, 'box/Obsidian/index.html')).href + boat + '&on=2019-05-01')
    await page.getByText('Earlier versions can be read when Caixa is running.').waitFor()
  }))
})
