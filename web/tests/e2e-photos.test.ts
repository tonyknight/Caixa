// The photo gallery at Caixa's own address, in a real browser against the real worker: photos, map,
// search and detail view work under the policy it is served with, and albums can be changed there.
import { mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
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
  async function open(work: (page: any, wrong: string[]) => Promise<void>, at = 'Photos/index.html', how: { folder?: boolean; look?: object } = {}) {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage(how.look)
      page.setDefaultTimeout(15_000)
      const wrong: string[] = []
      page.on('pageerror', (error: Error) => wrong.push(String(error)))
      page.on('console', (message: any) => { if (message.type() === 'error') wrong.push(message.text()) })
      page.on('requestfailed', (request: any) => { if (request.failure()?.errorText !== 'net::ERR_ABORTED') wrong.push(`${request.url()} ${request.failure()?.errorText}`) })
      page.on('response', (response: any) => { if (response.status() >= 400) wrong.push(`${response.status()} ${response.url()}`) })
      await page.goto(how.folder ? pathToFileURL(join(running.work, 'Box')).href + '/' + at : `${running.link.replace(/\/$/, '')}/box/${at}`)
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

  /** Go to a link or button by keyboard alone, and press it: Tab until it has the focus. */
  async function tabTo(page: any, name: RegExp, most = 80) {
    for (let i = 0; i < most; i++) {
      await page.keyboard.press('Tab')
      const at = await page.evaluate(() => {
        const one = document.activeElement as HTMLElement
        const box = one.getBoundingClientRect(), style = getComputedStyle(one)
        return { name: (one.getAttribute('aria-label') || one.textContent || (one as HTMLInputElement).placeholder || one.querySelector('img')?.alt || '').replace(/\s+/g, ' ').trim(),
          seen: box.width > 0 && box.height > 0 && (style.outlineStyle !== 'none' || style.boxShadow !== 'none') }
      })
      if (!name.test(at.name)) continue
      expect(at.seen, `the focus on ${at.name}`).toBe(true)
      await page.keyboard.press('Enter')
      return
    }
    throw new Error(`Tab never came to ${name}`)
  }

  const MODES = [
    { how: 'from the folder, light', folder: true, look: { colorScheme: 'light', viewport: { width: 1360, height: 900 } } },
    { how: 'from the folder, dark and narrow', folder: true, look: { colorScheme: 'dark', viewport: { width: 420, height: 860 } } },
    { how: 'served, light and narrow', folder: false, look: { colorScheme: 'light', viewport: { width: 420, height: 860 } } },
    { how: 'served, dark', folder: false, look: { colorScheme: 'dark', viewport: { width: 1360, height: 900 } } },
  ]
  it.each(MODES)('goes the whole way and back by keyboard alone: $how', async ({ how, folder, look }) => {
    await open(async (page, wrong) => {
      const wide = look.viewport.width > 800
      const fits = async (what: string) => expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `${what} is wider than the window`).toBeLessThanOrEqual(0)
      const roomy = async (what: string, part: string, least: number) => expect((await page.locator(part).first().boundingBox())!.width, what).toBeGreaterThan(least)
      const look_at = async (what: string) => { await fits(what); await shot(page, `way-${what}-${look.colorScheme}-${wide ? 'wide' : 'narrow'}`) }
      await look_at('index')
      await roomy('the search box', '.find-input', 150)
      await tabTo(page, /^Photos/)
      await page.waitForURL(/Photos\/index\.html/)
      await page.waitForFunction(() => [...document.querySelectorAll<HTMLImageElement>('.photo img')].some(one => one.naturalWidth > 0))
      await look_at('gallery')
      // A person, in the gallery and in the box
      await page.keyboard.press('/')
      await page.keyboard.type('person:"Ana Silva" ')
      await page.keyboard.press('Escape')
      if (!wide) await tabTo(page, /^The panel on the left$/)  // (folded away in a narrow window)
      await tabTo(page, /^The page of Ana Silva$/)
      await page.waitForURL(/People\/Ana%20Silva\/Ana%20Silva\.html/)
      await page.waitForFunction(() => [...document.querySelectorAll<HTMLImageElement>('.pictures img')].some(one => one.naturalWidth > 0))
      await look_at('person')
      await roomy('their photos', '.pictures .row', 340)
      // A photo of them, larger in the gallery, then all of theirs, and back to the box
      await page.locator('.pictures .row a').first().focus()
      await page.keyboard.press('Enter')
      await page.waitForFunction(() => (document.querySelector<HTMLImageElement>('.detail img')?.naturalWidth ?? 0) > 0)
      await look_at('photo')
      await page.keyboard.press('Escape')
      await page.locator('.detail').waitFor({ state: 'hidden' })
      await tabTo(page, /Photo box$/)
      await page.waitForURL(/Box\/index\.html$|box\/index\.html$/)
      expect(wrong, how).toEqual([])
    }, 'index.html', { folder, look })
  }, 60_000)

  it('has a name for every control', async () => {
    for (const at of ['index.html#all', 'index.html#names', 'People/Ana%20Silva/Ana%20Silva.html', 'Photos/index.html']) await open(async page => {
      await page.waitForLoadState('networkidle')
      if (at.startsWith('People')) await page.getByRole('button', { name: 'Choose another face' }).click()
      await page.waitForTimeout(300)
      const session = await page.context().newCDPSession(page)
      const { nodes } = await session.send('Accessibility.getFullAXTree')
      const nameless = nodes.filter((node: any) => !node.ignored && node.role.value !== 'RootWebArea' && !node.name?.value.trim()
        && (node.role.value === 'image' || node.properties?.some((one: any) => one.name === 'focusable' && one.value.value)))
      expect(nameless.map((node: any) => node.role.value), at).toEqual([])
    }, at)
  }, 60_000)
})
