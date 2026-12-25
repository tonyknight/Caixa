// The photo gallery at Caixa's own address, in a real browser against the real worker: photos, map,
// search and detail view work under the policy it is served with, and albums can be changed there.
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import type { Page } from 'playwright'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildPhotos, canRun, playwright, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('the photo gallery, in a browser', () => {
  let running: Running

  beforeAll(async () => {
    running = await startCaixa()
    const photos = buildPhotos(mkdtempSync(join(tmpdir(), 'caixa-photos-')))
    expect((await running.rpc('box.create', { path: join(running.work, 'Box'), name: 'Photo box', owner: 'Maria Costa' })).ok).toBe(true)
    const started = await running.rpc('import.start', { collector: 'photos', source: photos })
    expect(started.ok, JSON.stringify(started)).toBe(true)
    let job
    for (let i = 0; i < 600; i++) {
      job = (await running.rpc('jobs.get', { job: started.result.id })).result
      if (!['queued', 'running'].includes(job.status)) break
      await new Promise(resolve => setTimeout(resolve, 200))
    }
    expect(job.status, JSON.stringify(job)).toBe('done')
  }, 180_000)
  afterAll(async () => { await running?.stop() })

  /** Open the gallery, and note everything the browser refuses or cannot do. */
  async function open(work: (page: Page, wrong: string[]) => Promise<void>, hash = '') {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage()
      page.setDefaultTimeout(15_000)
      const wrong: string[] = []
      page.on('pageerror', error => wrong.push(String(error)))
      page.on('console', message => { if (message.type() === 'error') wrong.push(message.text()) })
      page.on('requestfailed', request => { if (request.failure()?.errorText !== 'net::ERR_ABORTED') wrong.push(`${request.url()} ${request.failure()?.errorText}`) })
      page.on('response', response => { if (response.status() >= 400) wrong.push(`${response.status()} ${response.url()}`) })
      await page.goto(`${running.link.replace(/\/$/, '')}/box/Photos/index.html${hash}`)
      await work(page, wrong)
    } finally {
      await browser.close()
    }
  }

  it('shows the photos, the map and a photo, and the browser refuses nothing', async () => {
    await open(async (page, wrong) => {
      await page.waitForFunction(() => [...document.querySelectorAll<HTMLImageElement>('.photo img')].filter(one => one.naturalWidth > 0).length > 5, undefined, { timeout: 20_000 })
      await page.getByRole('region', { name: 'People', exact: true }).getByRole('link', { name: /^Ana Silva/ }).click()
      await page.waitForFunction(() => (window as any).qfoto.gallery.state.q === 'person:"Ana Silva"')
      await page.keyboard.press('/')
      await page.keyboard.type('date:2023 ')
      await page.waitForFunction(() => (window as any).qfoto.gallery.state.q === 'person:"Ana Silva" date:2023')
      await page.keyboard.press('Escape') // the suggestions
      await page.locator('.photo[tabindex="0"]').dblclick({ position: { x: 40, y: 40 } })
      await page.waitForFunction(() => (document.querySelector<HTMLImageElement>('.detail img')?.naturalWidth ?? 0) > 0)
      await page.keyboard.press('Escape')
      await page.locator('.detail').waitFor({ state: 'hidden' })
      await page.locator('.left .all').click()
      await page.getByRole('button', { name: 'Map', exact: true }).click()
      await page.locator('.map .mark').first().waitFor()
      expect(wrong).toEqual([])
    })
  }, 90_000)

  it('leads back to the box', async () => {
    await open(async (page, wrong) => {
      await page.getByRole('link', { name: 'Photo box' }).click()
      await page.waitForURL(/\/box\/index\.html$/)
      await page.locator('a[href="Photos/index.html"]').first().click()
      await page.waitForURL(/\/box\/Photos\/index\.html/)
      expect(wrong).toEqual([])
    })
  }, 60_000)

  it('makes an album there', async () => {
    await open(async (page, wrong) => {
      await page.locator('.photo img').first().waitFor({ timeout: 20_000 })
      expect(await page.getByRole('button', { name: 'New album or folder' }).count()).toBe(1)
      const made = await page.evaluate(async () => {
        const at = document.querySelector<HTMLMetaElement>('meta[name="qfoto-changes"]')!.content
        const said = await fetch(at, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ do: 'make', kind: 'smart', name: 'Summers', query: 'date:2023' }) })
        return said.status
      })
      expect(made).toBe(200)
      await page.reload()
      await page.getByText('Summers').first().waitFor({ timeout: 20_000 })
      expect(wrong).toEqual([])
    })
  }, 60_000)
})
