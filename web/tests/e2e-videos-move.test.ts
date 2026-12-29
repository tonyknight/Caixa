// The videos among the photos of a box from before go to the home videos, from Settings, in a real browser against
// the real worker (Istanbul/QVideo, D40).
import { join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildOlderLibrary, canRun, playwright, shot, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('moving the videos of the photo library, in a browser', () => {
  let running: Running

  beforeAll(async () => {
    running = await startCaixa()
    expect((await running.rpc('box.create', { path: join(running.work, 'Box'), name: 'Our box', owner: 'Maria Costa' })).ok).toBe(true)
    buildOlderLibrary(join(running.work, 'Box'))
    await finished(await running.rpc('photos.scan', {}))
  }, 180_000)
  afterAll(async () => { await running?.stop() })

  async function finished(started: any) {
    expect(started.ok, JSON.stringify(started)).toBe(true)
    let job
    for (let i = 0; i < 600; i++) {
      job = (await running.rpc('jobs.get', { job: started.result.id })).result
      if (!['queued', 'running'].includes(job.status)) break
      await new Promise(resolve => setTimeout(resolve, 200))
    }
    expect(job.status, JSON.stringify(job)).toBe('done')
  }

  it('says what will happen, moves them, and has them on their own page', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage({ viewport: { width: 1280, height: 1000 } })
      page.setDefaultTimeout(30_000)
      const wrong: string[] = []
      page.on('pageerror', (error: Error) => wrong.push(String(error)))
      const tab = (name: string) => page.getByRole('button', { name, exact: true }).or(page.getByRole('link', { name, exact: true })).first()
      await page.goto(running.link)
      await tab('Settings').click()
      const card = page.getByRole('region', { name: 'Photos', exact: true })
      const move = card.getByRole('group', { name: 'Move the videos to Video' })
      await move.getByRole('button', { name: 'See what would move' }).click()
      await move.getByText(/^4 videos \(.+\) move to Home Videos, which is made for them in the folder Video\.$/).waitFor()
      await move.getByText('Summer (2), Films (2)').waitFor()
      await move.scrollIntoViewIfNeeded()
      await shot(page, 'videos-move')
      await move.getByRole('button', { name: 'Move them' }).click()
      await move.waitFor({ state: 'detached' })
      await card.getByText('3 photos', { exact: true }).waitFor()
      await page.getByRole('region', { name: 'Video', exact: true }).getByRole('group', { name: 'Home Videos' }).waitFor()
      await shot(page, 'videos-moved')
      await tab('Jobs').click()
      await page.getByRole('row', { name: /Videos moved out of the photos/ }).getByRole('button').first().click()
      await page.getByText('4 videos are in Home Videos now. Playlists made from albums: 2.').waitFor()
      await shot(page, 'videos-move-job')

      // Their own page has them, with the playlists; and the gallery has none any more.
      const at = running.link.replace(/\/$/, '')
      await page.goto(`${at}/box/Video/index.html#vault=Home%20Videos`)
      await page.getByText('Summer', { exact: true }).first().waitFor()
      await shot(page, 'videos-move-page')
      await page.goto(`${at}/box/Photos/index.html`)
      await page.waitForFunction(() => document.querySelectorAll('.photo img').length === 3)
      expect(wrong).toEqual([])
    } finally {
      await browser.close()
    }
  }, 120_000)
})
