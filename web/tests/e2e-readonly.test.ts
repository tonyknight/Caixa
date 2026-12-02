// A box opened read-only (`caixa serve --read-only`): the pages show no tool that changes the box, and
// still read: the find box, the search inside an identity's texts, the documents' search.
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { buildFullBox, canRun, openCaixa, playwright, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip
vi.setConfig({ testTimeout: 240_000, hookTimeout: 120_000 })

run('A box open read-only, in a browser', () => {
  let running: Running
  let box: string
  const work = mkdtempSync(join(tmpdir(), 'caixa-readonly-'))

  beforeAll(async () => {
    const maker = await startCaixa({ work })
    try { box = await buildFullBox(maker) } finally { await maker.stop() }
    running = await startCaixa({ work, args: ['--read-only', '--box', box] })
  }, 300_000)
  afterAll(async () => { await running?.stop(); rmSync(work, { recursive: true, force: true }) })

  it('says so, and refuses every change', async () => {
    expect((await running.rpc('box.status')).result.read_only).toBe(true)
    const refused = await running.rpc('people.rename', { person: 1, name: 'Somebody' })
    expect(refused.ok).toBe(false)
    expect(refused.error.kind).toBe('read_only')
  })

  it('shows the index without a tool, and its tiles cannot be picked or dragged', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      const errors: string[] = []
      page.on('pageerror', (error: Error) => errors.push(String(error)))
      await page.goto(`${running.base}/box/index.html`)
      await page.locator('.sidebar a[data-view="dashboard"]').waitFor()
      // the entries and buttons that only a box that can change offers
      expect(await page.locator('.sidebar a[data-view="names"]').isVisible()).toBe(false)
      expect(await page.locator('#overview .row .btn').evaluateAll((els: HTMLElement[]) => els.filter(e => !e.hidden).length)).toBe(0)
      expect(await page.locator('#overview .row', { hasText: 'Names to match' }).isVisible()).toBe(false)
      await page.locator('.sidebar a[data-view="unassigned"]').click()
      await page.locator('#people .cell:visible').first().waitFor()
      expect(await page.locator('.hint:visible').count()).toBe(0)  // (no hint on how to sort, name or select)
      expect(await page.locator('#people .cell .tool:not(.window):visible').count()).toBe(0)
      expect(await page.locator('#people .tile[draggable="true"]').count()).toBe(0)
      expect(await page.locator('#people .tile[aria-pressed]').count()).toBe(0)
      expect(await page.locator('.sidebar .add:visible, .sidebar .remove-sub:visible').count()).toBe(0)
      await page.locator('#people .tile:visible').first().hover()
      expect(await page.locator('#people .cell .tool:not(.window):visible').count()).toBe(0)
      // a click does not select: it opens the page, as from disk
      expect(await page.locator('#said').textContent()).toContain('read-only')
      // a link to the names view lands on All
      await page.goto(`${running.base}/box/index.html#names`)
      await page.reload()  // (a link to it, from another page, lands on All)
      await page.getByRole('heading', { name: 'All people', level: 1 }).waitFor()
      expect(errors).toEqual([])
    } finally {
      await browser.close()
    }
  })

  it('shows an identity page without its tools, and reading inside its texts still works', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/People/Ana%20Costa/Ana%20Costa.html`)
      await page.getByRole('heading', { name: 'Ana Costa', level: 1 }).waitFor()
      expect(await page.locator('.bar .tools').isVisible()).toBe(false)
      expect(await page.getByRole('button', { name: 'Rename' }).count()).toBe(0)
      await page.locator('.years-toggles button').first().click()
      const search = page.getByPlaceholder('Words in the messages, mails and documents…')
      expect(await search.isDisabled()).toBe(false)
      await search.fill('lindo')
      await page.locator('.hits-panel').getByText('found inside the texts', { exact: false }).waitFor({ timeout: 30_000 })
    } finally {
      await browser.close()
    }
  })

  it('shows the document pages without a correction, and search and the find box still work', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/Documents/PDF/PDF.html`)
      await page.getByRole('searchbox', { name: 'Search every page' }).waitFor()
      expect(await page.locator('.sidebar a[data-view="names"]').isVisible()).toBe(false)
      await page.locator('.drow').first().waitFor()
      await page.locator('.drow').first().hover()
      expect(await page.locator('button.correct:visible, form.edit:visible, dialog.correct-dialog').count()).toBe(0)
      // the find box reads inside everything, as when it is not read-only
      await page.getByLabel('Search everything').fill('Supermercado')
      await page.locator('.find-results h3', { hasText: 'Inside documents' }).waitFor({ timeout: 30_000 })
    } finally {
      await browser.close()
    }
  })
})
