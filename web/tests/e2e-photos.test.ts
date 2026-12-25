// The photo gallery at Caixa's own address, in a real browser against the real worker: photos, map,
// search and detail view work under the policy it is served with, and albums can be changed there.
import { mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildPhotos, canRun, playwright, shot, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('the photo gallery, in a browser', () => {
  let running: Running

  beforeAll(async () => {
    running = await startCaixa()
    const photos = buildPhotos(mkdtempSync(join(tmpdir(), 'caixa-photos-')))
    expect((await running.rpc('box.create', { path: join(running.work, 'Box'), name: 'Photo box', owner: 'Maria Costa' })).ok).toBe(true)
    await bringIn('photos', photos)
  }, 180_000)
  afterAll(async () => { await running?.stop() })

  async function bringIn(collector: string, source: string) {
    const started = await running.rpc('import.start', { collector, source })
    expect(started.ok, JSON.stringify(started)).toBe(true)
    let job
    for (let i = 0; i < 600; i++) {
      job = (await running.rpc('jobs.get', { job: started.result.id })).result
      if (!['queued', 'running'].includes(job.status)) break
      await new Promise(resolve => setTimeout(resolve, 200))
    }
    expect(job.status, JSON.stringify(job)).toBe('done')
  }

  /** Open the gallery, and note everything the browser refuses or cannot do. */
  async function open(work: (page: any, wrong: string[]) => Promise<void>, at = 'Photos/index.html') {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage()
      page.setDefaultTimeout(15_000)
      const wrong: string[] = []
      page.on('pageerror', (error: Error) => wrong.push(String(error)))
      page.on('console', (message: any) => { if (message.type() === 'error') wrong.push(message.text()) })
      page.on('requestfailed', (request: any) => { if (request.failure()?.errorText !== 'net::ERR_ABORTED') wrong.push(`${request.url()} ${request.failure()?.errorText}`) })
      page.on('response', (response: any) => { if (response.status() >= 400) wrong.push(`${response.status()} ${response.url()}`) })
      await page.goto(`${running.link.replace(/\/$/, '')}/box/${at}`)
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

  it('makes a whole box of photos alone', async () => {
    await open(async (page, wrong) => {
      await page.locator('.overview, .ov-box').first().waitFor()
      await shot(page, 'photos-only')
      // Its people are identities like any other, in their category, and can be found.
      await page.locator('nav.sidebar a[href="#family"]').first().click()
      await page.locator('a.tile:visible', { hasText: 'Ana Silva' }).waitFor()
      await shot(page, 'photos-only-family')
      await page.getByRole('searchbox').first().fill('Ana Sil')
      await page.getByRole('link', { name: /Ana Silva/ }).first().waitFor()
      expect(wrong).toEqual([])
    }, 'index.html')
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

  it('asks whether two people with close names are one', async () => {
    const chat = join(mkdtempSync(join(tmpdir(), 'caixa-chat-')), '_chat.txt')
    writeFileSync(chat, '[04/07/2023, 10:00:00] Rosa Maria: Bom dia\n[04/07/2023, 10:01:00] Maria Costa: Bom dia, Rosa\n')
    await bringIn('whatsapp', chat)
    await open(async (page, wrong) => {
      const row = page.locator('.names-grid .row', { hasText: 'See the photos' })
      await row.getByRole('button', { name: 'Merge into Rosa Maria' }).waitFor()
      expect(await row.locator('.nc').first().textContent()).toMatch(/^Rosa\d+ photos?See the photos$/)
      await shot(page, 'names')
      await row.getByRole('button', { name: 'Merge into Rosa Maria' }).click()
      await row.getByText('Merged into Rosa Maria').waitFor()
      await row.getByRole('button', { name: 'Undo' }).click()
      await row.getByRole('button', { name: 'Keep apart' }).click()
      await row.getByText('Kept apart').waitFor()
      expect(wrong).toEqual([])
    }, 'index.html#names')
    const names = (await running.rpc('people.list', {})).result.people.map((person: any) => person.name)
    expect(names).toContain('Rosa')
    expect(names).toContain('Rosa Maria')
  }, 90_000)

  it('shows faces as they come into view, and the initials of one that is gone', async () => {
    await open(async page => {
      const asked: string[] = []
      page.on('request', (request: any) => { if (request.url().includes('/faces/')) asked.push(request.url()) })
      await page.reload()
      await page.locator('.ov-box').first().waitFor()
      await page.waitForLoadState('networkidle')
      expect(asked).toEqual([]) // the dashboard asks for none
      await page.locator('nav.sidebar a[href="#all"]').first().click()
      const face = page.locator('a.tile:visible', { hasText: 'Ana Silva' }).locator('.face')
      await page.waitForFunction(() => [...document.querySelectorAll<HTMLImageElement>('.tile .face img')].some(one => one.naturalWidth > 0))
      expect(asked.length).toBeGreaterThan(0)
      await shot(page, 'faces')
      await page.emulateMedia({ colorScheme: 'dark' })
      await shot(page, 'faces-dark')
      // Read aloud as the name; the picture says nothing of its own.
      expect(await face.getAttribute('aria-hidden')).toBe('true')
      expect(await face.locator('img').getAttribute('alt')).toBe('')
      await page.route('**/faces/**', (route: any) => route.fulfill({ status: 404, body: '' }))
      await page.reload()
      await face.locator('img').waitFor({ state: 'detached' })
      expect((await face.textContent()).trim()).toBe('AS')
      await face.click()
      await page.locator('.bar-face img').waitFor({ state: 'detached' })
      expect((await page.locator('.bar-face').textContent()).trim()).toBe('AS')
    }, 'index.html')
  }, 60_000)

  it('lets the owner choose another face, or the initials', async () => {
    await open(async (page, wrong) => {
      const panel = page.locator('.tool-panel'), standing = page.locator('.bar-face img')
      const before = await standing.getAttribute('src')
      await page.getByRole('button', { name: 'Choose another face' }).press('Enter')
      const faces = panel.getByRole('group', { name: 'Faces of Ana Silva' }).getByRole('button')
      await faces.first().waitFor()
      expect(await faces.count()).toBeGreaterThan(5)
      expect(await panel.getByRole('button', { name: 'Largest face' }).getAttribute('aria-pressed')).toBe('true')
      await faces.nth(2).press('Enter')
      await page.getByText('Saved. The other pages show it after Update the pages.').waitFor()
      expect(await faces.nth(2).getAttribute('aria-pressed')).toBe('true')
      expect(await standing.getAttribute('src')).not.toContain(before!.split('/').pop())
      await page.waitForFunction(() => document.querySelector<HTMLImageElement>('.bar-face img')!.naturalWidth > 0)
      await shot(page, 'choose-face')
      await panel.getByRole('button', { name: 'Initials instead' }).click()
      await standing.waitFor({ state: 'detached' })
      await page.reload()
      await page.getByRole('button', { name: 'Choose another face' }).click()
      await faces.first().waitFor()
      expect(await panel.getByRole('button', { name: 'Initials instead' }).getAttribute('aria-pressed')).toBe('true')
      await panel.getByRole('button', { name: 'Largest face' }).click()
      await page.getByText('Saved.').waitFor()
      expect(wrong).toEqual([])
    }, 'People/Ana%20Silva/Ana%20Silva.html')
  }, 60_000)

  it("shows someone's photos on their page, which lead to the gallery and back", async () => {
    await open(async (page, wrong) => {
      const latest = page.locator('.pictures')
      await page.waitForFunction(() => [...document.querySelectorAll<HTMLImageElement>('.pictures img')].filter(one => one.naturalWidth > 0).length > 5)
      await shot(page, 'person')
      const all = await page.locator('.filter-row .count').textContent()
      expect(all).toMatch(/^All 1[0-9] items$/)
      // A year shows that year's alone.
      await page.locator('.bar [data-year]').first().click()
      expect(await page.locator('.filter-row .count').textContent()).not.toBe(all)
      await page.locator('.bar .reset').click()
      await page.locator('main .entry[data-source="photos"] a').last().click()
      await page.waitForFunction(() => /^person:"Ana Silva" date:\d{4}-\d\d-\d\d$/.test((window as any).qfoto?.gallery?.state.q))
      await page.locator('.photo img').first().waitFor()
      await page.goBack()
      await latest.locator('.row a').first().click()
      await page.waitForFunction(() => (document.querySelector<HTMLImageElement>('.detail img')?.naturalWidth ?? 0) > 0)
      await page.goto(page.url().split('#')[0] + '#q=person:%22Ana+Silva%22')
      await page.locator('a[href*="People/Ana%20Silva/"]').first().click()
      await latest.waitFor()
      expect(wrong).toEqual([])
    }, 'People/Ana%20Silva/Ana%20Silva.html')
  }, 90_000)
})
