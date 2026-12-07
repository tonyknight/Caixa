// In All, a toggle narrows the view to the identities not sorted yet; there, with Caixa running, a click
// selects, Shift-click selects a range and the selection is dragged onto a category (as in Unassigned).
import { execFileSync } from 'node:child_process'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { canRun, openCaixa, playwright, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('Unassigned only, in All', () => {
  let running: Running
  let box: string
  const WHO = ['Ana Alves', 'Bruno Bento', 'Carla Cunha', 'Diogo Dias', 'Eva Esteves']

  beforeAll(async () => {
    running = await startCaixa()
    box = join(running.work, 'Box')
    expect((await running.rpc('box.create', { path: box, name: 'Sorting box', owner: 'Maria Costa' })).ok).toBe(true)
    const archive = join(mkdtempSync(join(tmpdir(), 'caixa-vm-')), 'Voicemail.zip')
    const code = [
      'import sys, zipfile',
      'z = zipfile.ZipFile(sys.argv[1], "w")',
      `for n, who in enumerate(${JSON.stringify(WHO)}): z.writestr(f"vm/(2019-01-0{n + 1}) 10 00 00 - {who}.amr", "a")`,
      'z.close()',
    ].join('\n')
    execFileSync('python', ['-c', code, archive])
    const started = await running.rpc('import.start', { collector: 'voicemail', source: archive })
    for (let i = 0; i < 600; i++) {
      const job = (await running.rpc('jobs.get', { job: started.result.id })).result
      if (job.status === 'done') break
      if (['failed', 'cancelled'].includes(job.status)) throw new Error(job.error)
      await new Promise(resolve => setTimeout(resolve, 200))
    }
    // one of them is sorted already
    expect((await running.rpc('people.categorize', { people: [WHO[4]], category: 'friends' })).ok).toBe(true)
  }, 180_000)
  afterAll(async () => { await running?.stop() })

  it('narrows All to the unassigned, selects a range with Shift, and drags it onto a category', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/index.html`)
      await page.locator('.sidebar a[data-view="all"]').click()
      await page.getByRole('heading', { name: 'All people' }).waitFor()
      const toggle = page.getByRole('button', { name: /^Unassigned only/ })
      expect(await toggle.locator('b').textContent()).toBe('4')
      expect(await page.locator('#people .tile:visible').count()).toBe(5)
      // on: only the identities not sorted yet; the sidebar's own numbers are not narrowed by it
      await toggle.click()
      expect(await toggle.getAttribute('aria-pressed')).toBe('true')
      expect(await page.locator('#people .tile:visible').count()).toBe(4)
      expect(await page.locator('#people .tile:visible .cat').allTextContents()).toEqual(['Unassigned', 'Unassigned', 'Unassigned', 'Unassigned'])
      expect(await page.locator('.sidebar a[data-view="all"] .n').textContent()).toBe('5')
      // a click selects (it does not open the page), Shift-click selects up to it
      const tiles = page.locator('#people .tile:visible')
      await tiles.nth(0).click()
      await tiles.nth(2).click({ modifiers: ['Shift'] })
      await expect.poll(() => page.locator('#picked').textContent()).toBe('3 selected')
      expect(page.url()).toContain('index.html')
      expect(await page.locator('#actions').isVisible()).toBe(true)
      // dragged onto Family
      await tiles.nth(0).evaluate((tile: HTMLElement) => {
        const family = document.querySelector('.sidebar a[data-category="family"]')!
        const data = new DataTransfer()
        tile.dispatchEvent(new DragEvent('dragstart', { bubbles: true, cancelable: true, dataTransfer: data }))
        family.dispatchEvent(new DragEvent('dragenter', { bubbles: true, cancelable: true, dataTransfer: data }))
        family.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: data }))
        family.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: data }))
        tile.dispatchEvent(new DragEvent('dragend', { bubbles: true, cancelable: true, dataTransfer: data }))
      })
      await page.getByText('3 people moved to Family.').waitFor({ timeout: 30_000 })
      expect(await page.locator('#people .tile:visible').count()).toBe(1)  // they left the unassigned
      expect(await toggle.locator('b').textContent()).toBe('1')
      const saved = Object.fromEntries(((await running.rpc('people.list')).result.people as { name: string; category: string | null }[]).map(p => [p.name, p.category]))
      expect(WHO.slice(0, 3).map(n => saved[n])).toEqual(['family', 'family', 'family'])
      // off again: everyone, and a click opens a page as it always did (nothing is selected)
      await toggle.click()
      expect(await page.locator('#people .tile:visible').count()).toBe(5)
      expect(await page.locator('#picked').textContent()).toBe('')
      expect(await page.locator('#people .tile:visible .cat').allTextContents()).toEqual(expect.arrayContaining(['Family', 'Friends', 'Unassigned']))
    } finally {
      await browser.close()
    }
  }, 120_000)

  it('is only a filter from disk, and is hidden outside All', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage()
      await page.goto(pathToFileURL(join(box, 'index.html')).href)
      await page.locator('.sidebar a[data-view="all"]').click()
      const toggle = page.getByRole('button', { name: /^Unassigned only/ })
      await toggle.click()
      const unsorted = await page.locator('#people .tile:visible').count()
      expect(unsorted).toBeGreaterThan(0)
      await page.locator('#people .tile:visible').first().click({ modifiers: ['Shift'] }).catch(() => {})
      expect(await page.locator('#picked').textContent()).toBe('')  // nothing is selected from disk
      await page.locator('.sidebar a[data-view="friends"]').click()
      expect(await toggle.isHidden()).toBe(true)
    } finally {
      await browser.close()
    }
  }, 120_000)
})
