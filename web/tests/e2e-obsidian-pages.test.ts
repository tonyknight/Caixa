// The notes on the box's first page, in a real browser: the left bar, the card, the find box and the words in them (Istanbul/Obsidian, D35, R12).
import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { canRun, playwright, repository, shot, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('notes on the first page', () => {
  const work = mkdtempSync(join(tmpdir(), 'caixa-notes-page-'))
  let browser: any, caixa: Running
  const file = pathToFileURL(join(work, 'box/index.html')).href
  beforeAll(async () => {
    execFileSync('python', ['tests/fixtures/note_box.py', work, 'whole'], { cwd: repository, env: { ...process.env, PYTHONPATH: repository } })
    caixa = await startCaixa({ args: ['--read-only', '--box', join(work, 'box')] })
    browser = await playwright()!.chromium.launch()
  }, 120_000)
  afterAll(async () => { await browser?.close(); await caixa?.stop(); rmSync(work, { recursive: true, force: true }) })

  async function first(address: string, look: object, then: (page: any) => Promise<void>) {
    const context = await browser.newContext({ viewport: { width: 1400, height: 900 }, ...look })
    try {
      const page = await context.newPage(), wrong: string[] = []
      page.setDefaultTimeout(3_000)
      page.on('pageerror', (error: Error) => wrong.push(String(error)))
      await page.goto(address)
      await then(page)
      expect(wrong).toEqual([])
    } finally { await context.close() }
  }

  it('leads from the left bar and the card to the notes', () => first(file, {}, async page => {
    const group = page.locator('.sidebar [data-section=group-obsidian]')
    if (!await group.getByRole('link', { name: 'My Vault' }).isVisible()) await group.locator('summary, button').first().click()
    await shot(page, 'obsidian-first-page')
    await group.getByRole('link', { name: 'My Vault' }).click()
    await page.locator('.middle > *').first().waitFor()
    expect(await page.evaluate('reader.shown.vault.name')).toBe('My Vault')
    await page.goBack()
    await page.locator('a.ov-source', { hasText: 'Obsidian' }).click()
    await page.getByRole('link', { name: 'Large' }).first().waitFor()
  }))

  it('finds a note by its title and its other name, from the folder', () => first(file, { colorScheme: 'dark' }, async page => {
    await page.locator('.find-input').fill('the boat')
    const found = page.locator('.find-results section', { hasText: 'Notes' })
    await found.waitFor()
    expect(await found.locator('small').allInnerTexts()).toContain('My Vault · Projects · 2020-08-21')
    await shot(page, 'obsidian-found')
    await found.locator('a').first().click()
    await page.locator('.note h1').first().waitFor()
    expect(await page.locator('.note h1').first().innerText()).toBe('Boat')
  }))

  it('finds words in notes apart from those in messages, when Caixa runs', () => first(`${caixa.base}/box/index.html`, {}, async page => {
    await page.locator('.find-input').fill('about water')
    const found = page.locator('.find-results section', { hasText: 'Inside notes' })
    await found.waitFor()
    expect(await found.locator('a').allInnerTexts()).toContain('\u00c1gua · My Vault')
    await shot(page, 'obsidian-words')
    await found.locator('a', { hasText: '\u00c1gua · My Vault' }).click()
    await expect.poll(() => page.locator('.note h1').first().innerText()).toBe('\u00c1gua')
  }))
})
