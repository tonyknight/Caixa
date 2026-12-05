// The library workbench in a real browser against the real worker: scan a folder of PDFs, have names proposed with what
// they were read from, accept, edit and open one, rename in place, undo; and nothing to change in a box open read-only.
// Synthetic PDFs only.
import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, readdirSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { canRun, jobDone, openCaixa, playwright, repository, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

/** A folder of three PDFs: one named for the organized import, two leftovers (one with a date on its page). */
function buildLibrary(into: string): string {
  const code = [
    'import sys',
    'from pathlib import Path',
    'import pymupdf',
    'folder = Path(sys.argv[1]) / "library"',
    'folder.mkdir(parents=True)',
    'for name, line in (("(2024-03-12) Water bill (Águas do Vale).pdf", "Water bill"), ("Insurance_2023-05 (Maria Costa).pdf", "Policy issued 17 May 2023"), ("Receipt.pdf", "Receipt 12 March 2024")):',
    '    document = pymupdf.open()',
    '    document.new_page().insert_text((72, 72), line)',
    '    document.save(folder / name)',
    '    document.close()',
    'print(folder)',
  ].join('\n')
  return execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' }).trim().split('\n').pop()!
}

run('the library workbench, in a browser', () => {
  let running: Running
  let library: string

  beforeAll(async () => {
    running = await startCaixa()
    expect((await running.rpc('box.create', { path: join(running.work, 'Box'), name: 'Library box', owner: 'Maria Costa' })).ok).toBe(true)
    library = buildLibrary(mkdtempSync(join(tmpdir(), 'caixa-library-')))
  }, 120_000)
  afterAll(async () => { await running?.stop() })

  it('scans, proposes, reviews, renames in place, undoes and hands the ready ones to the import', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.getByRole('navigation').getByRole('button', { name: 'Maintenance' }).click()
      const card = page.getByRole('region', { name: 'Library: name the PDFs that were left over' })
      const back = async () => { await page.getByRole('navigation').getByRole('button', { name: 'Maintenance' }).click(); await card.waitFor() }
      await card.getByLabel('Folder of PDFs').fill(library)
      await card.getByRole('button', { name: 'Scan', exact: true }).click()
      const jobs = async (kind: string) => ((await running.rpc('jobs.list', {})).result as { id: number; kind: string }[]).filter(j => j.kind === kind)
      await expect.poll(async () => (await jobs('library-scan')).length, { timeout: 30_000 }).toBe(1)
      await jobDone(running, { ok: true, result: (await jobs('library-scan'))[0] })
      await back()  // (starting a job shows it on the Jobs page; the card reads the sidecar again when it comes back)
      await card.getByText('1 ready for the organized import, 2 left over').waitFor()
      // propose names for the two leftovers
      await card.getByRole('button', { name: 'Propose names' }).click()
      await expect.poll(async () => (await jobs('library-analyze')).length, { timeout: 30_000 }).toBe(1)
      await jobDone(running, { ok: true, result: (await jobs('library-analyze'))[0] }, 180_000)
      await back()
      await card.getByRole('button', { name: 'Refresh' }).click()  // (and by hand)
      const insurance = card.getByRole('row').filter({ hasText: 'Insurance_2023-05 (Maria Costa).pdf' })
      await expect.poll(() => insurance.getByLabel('Proposed name for Insurance_2023-05 (Maria Costa).pdf').inputValue(), { timeout: 15_000 }).toBe('(2023-05-17) Insurance (Maria Costa)')
      await insurance.getByText('90%').waitFor()
      await insurance.getByText('Evidence').click()
      await insurance.getByText(/“17 May 2023” \(page 1\)/).waitFor()
      const receipt = card.getByRole('row').filter({ hasText: 'Receipt.pdf' })
      await receipt.getByText('missing date, author').waitFor()
      // the PDF opens over the page, from the route the sidecar serves (and nothing else is served)
      await receipt.getByRole('button', { name: 'Open' }).click()
      const dialog = page.getByRole('dialog', { name: 'Showing Receipt.pdf' })
      const source = await dialog.locator('iframe').getAttribute('src')
      expect(source).toMatch(/^\/library\/\d+$/)
      const served = await page.request.get(`${running.base}${source}`)
      expect(served.status()).toBe(200)
      expect((await served.body()).subarray(0, 4).toString()).toBe('%PDF')
      expect((await page.request.get(`${running.base}/library/99999`)).status()).toBe(404)
      await dialog.getByRole('button', { name: 'Close' }).click()
      // accept the confident one, edit the other
      await card.getByRole('button', { name: 'Accept all confident' }).click()
      await card.getByText('Accepted: 1.').waitFor()
      await receipt.getByLabel('Proposed name for Receipt.pdf').fill('(2024-03-12) Receipt (Maria Costa)')
      await receipt.getByRole('button', { name: 'Save edit' }).click()
      await card.getByRole('button', { name: 'Rename accepted (2)' }).waitFor()
      // rename in place
      await card.getByRole('button', { name: 'Rename accepted (2)' }).click()
      await expect.poll(async () => (await jobs('library-rename')).length, { timeout: 30_000 }).toBe(1)
      const renamed = await jobDone(running, { ok: true, result: (await jobs('library-rename'))[0] })
      expect(renamed.result.refused, JSON.stringify(renamed.result)).toEqual([])
      expect(renamed.result.renamed).toBe(2)
      expect(readdirSync(library).sort()).toEqual([
        '(2023-05-17) Insurance (Maria Costa).pdf', '(2024-03-12) Receipt (Maria Costa).pdf', '(2024-03-12) Water bill (Águas do Vale).pdf',
      ])
      // undo the last rename: that file has its old name back
      await back()
      await card.getByRole('button', { name: 'Undo last rename' }).click()
      await card.getByText(/has its old name back\./).waitFor()
      expect(readdirSync(library).filter(name => !name.startsWith('('))).toHaveLength(1)
      expect(existsSync(join(library, '(2024-03-12) Water bill (Águas do Vale).pdf'))).toBe(true)
      // the hand-off: the two named ones are filed and deleted; what is left is what was never named
      await card.getByRole('button', { name: 'Import the ready ones (2)' }).click()
      const sure = page.getByRole('alertdialog')
      await sure.getByText(/cannot be undone/).waitFor()
      await sure.getByRole('button', { name: 'Import and delete the originals' }).click()
      await expect.poll(async () => (await jobs('import')).length, { timeout: 30_000 }).toBe(1)
      const imported = await jobDone(running, { ok: true, result: (await jobs('import'))[0] }, 180_000)
      expect(imported.result.inserted).toBe(2)
      expect(imported.result.library.leftover).toBe(1)
      expect(readdirSync(library)).toEqual(['Receipt.pdf'])
      expect(((await running.rpc('documents.list', {})).result.documents as unknown[]).length).toBe(2)
      await back()
      await card.getByText('0 ready for the organized import, 1 left over').waitFor()
      expect(await card.getByRole('button', { name: /^Import the ready ones/ }).count()).toBe(0)
    } finally {
      await browser.close()
    }
  }, 300_000)
})

run('the library workbench, read-only', () => {
  let reader: Running
  const work = mkdtempSync(join(tmpdir(), 'caixa-library-readonly-'))
  beforeAll(async () => {
    const maker = await startCaixa({ work })
    const box = join(work, 'Box')
    try {
      expect((await maker.rpc('box.create', { path: box, name: 'Library box', owner: 'Maria Costa' })).ok).toBe(true)
      const folder = buildLibrary(mkdtempSync(join(tmpdir(), 'caixa-library-')))
      await jobDone(maker, await maker.rpc('library.scan', { folder }))
    } finally { await maker.stop() }
    reader = await startCaixa({ work, args: ['--read-only', '--box', box] })
  }, 120_000)
  afterAll(async () => { await reader?.stop() })

  it('shows what was scanned and offers nothing to change', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, reader)
      await page.getByRole('navigation').getByRole('button', { name: 'Maintenance' }).click()
      const card = page.getByRole('region', { name: 'Library: name the PDFs that were left over' })
      await card.getByText('1 ready for the organized import, 2 left over').waitFor()
      for (const name of ['Scan', 'Propose names', 'Accept all confident', 'Undo last rename']) expect(await card.getByRole('button', { name, exact: true }).count()).toBe(0)
      expect(await card.getByRole('button', { name: /^Import the ready ones/ }).count()).toBe(0)
    } finally {
      await browser.close()
    }
  }, 120_000)
})
