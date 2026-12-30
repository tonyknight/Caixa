// From an identity's page to the notes about them, and back, in a real browser (Istanbul/Obsidian, D33, D34, R11).
import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { canRun, playwright, repository, shot } from './e2e-support.ts'
import { openNotes } from './e2e-obsidian-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('notes and identities', () => {
  const work = mkdtempSync(join(tmpdir(), 'caixa-notes-people-'))
  const at = (path: string) => pathToFileURL(join(work, 'box', path)).href
  const note = (path: string) => `${at('Obsidian/index.html')}#vault=My%20Vault&note=${encodeURIComponent(path)}`
  let browser: any
  beforeAll(async () => {
    execFileSync('python', ['tests/fixtures/note_box.py', work, 'whole', 'Ana Cruz', 'Rui Prado'], { cwd: repository, env: { ...process.env, PYTHONPATH: repository } })
    browser = await playwright()!.chromium.launch()
  }, 120_000)
  afterAll(async () => { await browser?.close(); rmSync(work, { recursive: true, force: true }) })

  it('leads from their page to their own note, and back', async () => {
    const context = await browser.newContext({ viewport: { width: 1400, height: 900 } })
    try {
      const page = await context.newPage()
      page.setDefaultTimeout(3_000)
      await page.goto(at('People/Ana Cruz/Ana Cruz.html'))
      await shot(page, 'obsidian-identity')
      await page.getByRole('link', { name: 'Their own note in My Vault' }).click()
      await page.locator('.note h1').first().waitFor()
      expect(await page.locator('.note h1').first().innerText()).toBe('Ana Cruz')
      await shot(page, 'obsidian-own-note')
      await page.getByRole('link', { name: 'The page of Ana Cruz' }).click()
      await page.waitForURL(/People\/Ana%20Cruz\/Ana%20Cruz\.html$/)
    } finally { await context.close() }
  })

  it('leads to them from a link to a note that was never written, in the text and beside it', () => openNotes(browser, note('Trips/Lake'), async page => {
    const ways = page.locator('a.person')
    expect(await ways.count()).toBeGreaterThan(0)
    expect(new Set(await ways.evaluateAll((all: any[]) => all.map(one => one.getAttribute('href'))))).toEqual(new Set(['../People/Rui%20Prado/Rui%20Prado.html']))
    await shot(page, 'obsidian-never-written')
    await ways.first().click()
    await page.waitForURL(/Rui%20Prado\.html$/)
  }, { viewport: { width: 1400, height: 900 }, colorScheme: 'dark' }))

  it('says of a note that nobody has the name of, that it was never written', () => openNotes(browser, note('Projects/Boat'), async page => {
    expect(await page.locator('.said a.person').count()).toBe(0)
  }))
})
