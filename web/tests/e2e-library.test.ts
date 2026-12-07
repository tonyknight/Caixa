// Name leftover PDFs, in a real browser against the real worker: look at a folder, see what was found in groups, open a
// PDF, finish a name by hand, rename and import in one step, see what is left, name the last by hand and look again.
// It never leaves the Maintenance tab. Synthetic PDFs only.
import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, readdirSync, renameSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { canRun, jobDone, openCaixa, playwright, repository, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

/** A folder of four PDFs: one named for the import by hand, and three leftovers (one with a date on its page). */
function buildLibrary(into: string): string {
  const code = [
    'import sys',
    'from pathlib import Path',
    'import pymupdf',
    'folder = Path(sys.argv[1]) / "library"',
    'folder.mkdir(parents=True)',
    'for name, line in (("(2024-03-12) Water bill (Águas do Vale).pdf", "Water bill"), ("Insurance_2023-05 (Maria Costa).pdf", "Policy issued 17 May 2023"), ("Receipt.pdf", "Receipt 12 March 2024"), ("Lease.pdf", "A lease")):',
    '    document = pymupdf.open()',
    '    document.new_page().insert_text((72, 72), line)',
    '    document.save(folder / name)',
    '    document.close()',
    'print(folder)',
  ].join('\n')
  return execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' }).trim().split('\n').pop()!
}

run('naming leftover PDFs, in a browser', () => {
  let running: Running
  let library: string

  beforeAll(async () => {
    running = await startCaixa()
    expect((await running.rpc('box.create', { path: join(running.work, 'Box'), name: 'Library box', owner: 'Maria Costa' })).ok).toBe(true)
    library = buildLibrary(mkdtempSync(join(tmpdir(), 'caixa-library-')))
  }, 120_000)
  afterAll(async () => { await running?.stop() })

  it('looks, reviews, renames and imports in one step, and looks again', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.getByRole('navigation').getByRole('button', { name: 'Maintenance' }).click()
      const folder = page.getByRole('region', { name: '1. Folder' })
      const found = page.getByRole('region', { name: '2. What was found' })
      await folder.getByLabel('Folder of PDFs to name').fill(library)
      await folder.getByRole('button', { name: 'Look for names' }).click()
      // the progress shows here, and the tab is not left; when it ends, the groups appear
      await found.getByRole('tab', { name: /^Nothing found \(/ }).waitFor({ timeout: 60_000 })
      await folder.getByText(/^4 PDFs looked at: 3 new proposals, 1 already named for the import, 3 not yet\.$/).waitFor()
      await found.getByRole('tab', { name: 'Can be named (1)' }).waitFor()
      await found.getByRole('tab', { name: 'Nothing found (2)' }).waitFor()
      // the name column can be widened by dragging its edge, and the box in it grows with it; the list sorts by sureness
      const sureHeader = found.getByRole('columnheader', { name: /Sure/ })
      expect(await sureHeader.getAttribute('aria-sort')).toBe('descending')  // (the surest first)
      await sureHeader.getByRole('button').click()
      await found.getByRole('columnheader', { name: /Sure/ }).and(page.locator('[aria-sort="ascending"]')).waitFor()
      await found.getByRole('columnheader', { name: /Sure/ }).getByRole('button').click()
      const nameBox = found.getByLabel('Proposed name for Insurance_2023-05 (Maria Costa).pdf')
      const narrow = (await nameBox.boundingBox())!.width
      const edge = (await found.getByRole('separator', { name: 'Resize the proposed name column' }).boundingBox())!
      await page.mouse.move(edge.x + edge.width / 2, edge.y + edge.height / 2)
      await page.mouse.down()
      await page.mouse.move(edge.x + edge.width / 2 + 300, edge.y + edge.height / 2, { steps: 5 })
      await page.mouse.up()
      expect((await nameBox.boundingBox())!.width).toBeGreaterThan(narrow + 250)
      // the sure one is ticked, with the page's day as its evidence
      const insurance = found.getByRole('row').filter({ hasText: 'Insurance_2023-05 (Maria Costa).pdf' })
      expect(await insurance.getByRole('checkbox').isChecked()).toBe(true)
      await insurance.getByText('90%').waitFor()
      await insurance.getByText('Why').click()
      await insurance.getByText(/“17 May 2023” \(page 1\)/).waitFor()
      // the PDF opens over the page, from the route the sidecar serves; anything else is not served
      await insurance.getByRole('button', { name: 'Open' }).click()
      const dialog = page.getByRole('dialog', { name: 'Showing Insurance_2023-05 (Maria Costa).pdf' })
      const source = await dialog.locator('iframe').getAttribute('src')
      expect(source).toMatch(/^\/library\/\d+$/)
      const served = await page.request.get(`${running.base}${source}`)
      expect(served.status()).toBe(200)
      expect((await served.body()).subarray(0, 4).toString()).toBe('%PDF')
      expect((await page.request.get(`${running.base}/library/99999`)).status()).toBe(404)
      await dialog.getByRole('button', { name: 'Close' }).click()
      // nothing found for the receipt: finish its name by hand, then tick it
      await found.getByRole('tab', { name: 'Nothing found (2)' }).click()
      const receipt = found.getByRole('row').filter({ hasText: 'Receipt.pdf' })
      expect(await receipt.getByRole('checkbox').isDisabled()).toBe(true)
      await receipt.getByLabel('Proposed name for Receipt.pdf').fill('(2024-03-12) Receipt (Maria Costa)')
      const lease = found.getByRole('row').filter({ hasText: 'Lease.pdf' })
      await lease.getByLabel('Proposed name for Lease.pdf').fill('(2022) Lease (Maria Costa)')
      // Shift-click ticks a whole run: the lease, then the receipt below it with Shift held
      await found.getByText(/Hold Shift and click/).waitFor()
      await lease.getByRole('checkbox').click()
      await receipt.getByRole('checkbox').click({ modifiers: ['Shift'] })
      expect(await lease.getByRole('checkbox').isChecked()).toBe(true)
      expect(await receipt.getByRole('checkbox').isChecked()).toBe(true)
      await lease.getByRole('checkbox').uncheck()  // (the lease is named by hand later)
      expect(await receipt.getByRole('checkbox').isChecked()).toBe(true)
      // one button: renames the two ticked and imports them with the one already named
      const go = page.getByRole('region', { name: '3. Rename and import' })
      await go.getByText('+ 1 already named').waitFor()
      await go.getByRole('button', { name: 'Rename and import 2' }).click()
      const sure = page.getByRole('alertdialog')
      await sure.getByText(/cannot be undone/).waitFor()
      await sure.getByText(/the tags in your file names stay/).waitFor()
      await sure.getByRole('button', { name: 'Rename and import, and delete the originals' }).click()
      const left = page.getByRole('region', { name: '4. What is left' })
      await left.getByText('2 renamed, 3 imported. 1 left.').waitFor({ timeout: 120_000 })
      await left.getByText('Lease.pdf').waitFor()
      expect(readdirSync(library)).toEqual(['Lease.pdf'])
      expect(((await running.rpc('documents.list', {})).result.documents as unknown[]).length).toBe(3)
      // name the last by hand, in the folder, and look again
      renameSync(join(library, 'Lease.pdf'), join(library, '(2022) Lease (Maria Costa).pdf'))
      await left.getByRole('button', { name: 'Look again' }).click()
      await folder.getByText('1 PDFs looked at: 0 new proposals, 1 already named for the import, 0 not yet.').waitFor({ timeout: 60_000 })
      await go.getByRole('button', { name: 'Rename and import 0' }).click()
      await page.getByRole('alertdialog').getByRole('button', { name: 'Rename and import, and delete the originals' }).click()
      await left.getByText('0 renamed, 1 imported. 0 left.').waitFor({ timeout: 120_000 })
      // start over releases the pass: what was done and said, ticks and names, are gone; the box and the folder are not touched
      await folder.getByRole('button', { name: 'Start over' }).click()
      await left.waitFor({ state: 'detached' })
      await found.getByRole('tab', { name: 'Can be named (0)' }).waitFor()
      expect(((await running.rpc('documents.list', {})).result.documents as unknown[]).length).toBe(4)
      expect(readdirSync(library)).toEqual([])
      expect(readdirSync(library)).toEqual([])
      expect(existsSync(library)).toBe(true)
      expect(((await running.rpc('documents.list', {})).result.documents as unknown[]).length).toBe(4)
    } finally {
      await browser.close()
    }
  }, 300_000)
})

run('naming leftover PDFs, read-only', () => {
  let reader: Running
  const work = mkdtempSync(join(tmpdir(), 'caixa-library-readonly-'))
  beforeAll(async () => {
    const maker = await startCaixa({ work })
    const box = join(work, 'Box')
    try {
      expect((await maker.rpc('box.create', { path: box, name: 'Library box', owner: 'Maria Costa' })).ok).toBe(true)
      const folder = buildLibrary(mkdtempSync(join(tmpdir(), 'caixa-library-')))
      await jobDone(maker, await maker.rpc('library.look', { folder }), 120_000)
    } finally { await maker.stop() }
    reader = await startCaixa({ work, args: ['--read-only', '--box', box] })
  }, 180_000)
  afterAll(async () => { await reader?.stop() })

  it('shows what was found and offers nothing to change', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, reader)
      await page.getByRole('navigation').getByRole('button', { name: 'Maintenance' }).click()
      const found = page.getByRole('region', { name: '2. What was found' })
      await found.getByRole('tab', { name: 'Can be named (1)' }).waitFor()
      const insurance = found.getByRole('row').filter({ hasText: 'Insurance_2023-05 (Maria Costa).pdf' })
      expect(await insurance.getByRole('checkbox').isDisabled()).toBe(true)
      expect(await page.getByRole('button', { name: 'Look for names' }).count()).toBe(0)
      expect(await page.getByRole('button', { name: /^Rename and import/ }).count()).toBe(0)
    } finally {
      await browser.close()
    }
  }, 120_000)
})
