// Names to match, in a real browser, served by the real `caixa serve`: the names imports found, each
// matched to an identity or made into a new one, with one count of them in the sidebar, the view and
// Needs you; from disk neither the view nor its entry shows.
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { buildDocumentsBox, buildFixtures, canRun, openCaixa, playwright, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip
vi.setConfig({ testTimeout: 180_000 })

run('Names to match, in a browser', () => {
  let running: Running
  let box: string

  const finished = async (started: { ok: boolean; result?: any }) => {
    expect(started.ok, JSON.stringify(started)).toBe(true)
    const end = Date.now() + 120_000
    while (Date.now() < end) {
      const job = (await running.rpc('jobs.get', { job: started.result.id })).result
      if (['done', 'failed', 'cancelled'].includes(job.status)) { expect(job.status, job.error).toBe('done'); return }
      await new Promise(resolve => setTimeout(resolve, 200))
    }
    throw new Error('the job did not finish')
  }
  const waiting = async () => ((await running.rpc('identities.names', {})).result.names as { id: number; name: string; status: string; best: any }[])

  beforeAll(async () => {
    running = await startCaixa()
    const fixtures = buildFixtures(mkdtempSync(join(tmpdir(), 'caixa-fixtures-')))
    box = buildDocumentsBox(running.work)  // the PDF family, read by the stand-in model: several authors found
    expect((await running.rpc('box.open', { path: box })).ok).toBe(true)
    // an identity that one of the authors is close to, so a row has a best match
    expect((await running.rpc('people.link', { service: 'WhatsApp', identifier: 'Banco Atlântico Portugal', person: 'Banco Atlântico Portugal' })).ok).toBe(true)
    await finished(await running.rpc('import.start', { collector: 'whatsapp', source: join(fixtures.whatsapp!, 'WhatsApp Chat - Ana Costa', '_chat.txt') }))
  }, 300_000)
  afterAll(async () => { await running?.stop() })

  it('lists the names waiting, matches one, makes another an identity, and undoes it', async () => {
    const before = await waiting()
    expect(before.length).toBeGreaterThanOrEqual(2)
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/index.html`)
      const entry = page.locator('.sidebar a[data-view="names"]')
      await entry.waitFor()
      const number = async () => Number((await entry.locator('.n').textContent())!.replace(/\D/g, ''))
      expect(await number()).toBe(before.length)
      // under Unrecognized, and the same number under Needs you
      expect(await page.locator('.sidebar a[data-view="unrecognized"] + a[data-view="names"]').count()).toBe(1)
      await page.locator('.sidebar a[data-view="dashboard"]').click()
      const needs = page.locator('#overview .row', { hasText: 'Names to match' }).locator('b')
      expect(Number((await needs.textContent())!.replace(/\D/g, ''))).toBe(before.length)

      await entry.click()
      await page.getByRole('heading', { name: 'Names to match', level: 1 }).waitFor()
      await page.locator('.names-grid .row').first().waitFor()
      // tabs by source: All, and PDF authors (the only source waiting here)
      expect(await page.locator('.names-tabs button').allTextContents()).toEqual([`All ${before.length}`, `PDF authors ${before.length}`])
      // the hint once, on the topmost open row; nothing like Another, New identity or Just a tag
      const hints = await page.locator('.names-grid .row input').evaluateAll((inputs: HTMLInputElement[]) => inputs.map(i => i.placeholder))
      expect(hints[0]).toBe('Or type a few letters of a name…')
      expect(hints.slice(1).every(h => h === '')).toBe(true)
      const text = await page.locator('#names').textContent()
      expect(text).not.toMatch(/Just a tag|Another…|New identity/)
      // the footer says how many wait
      await page.locator('#count', { hasText: `${before.length} names waiting` }).waitFor()

      // a close identity is offered, and one click matches it
      const close = before.find(n => n.best)!
      expect(close, JSON.stringify(before)).toBeDefined()
      const row = page.locator('.names-grid .row', { hasText: close.name }).first()
      await row.getByRole('button', { name: `Match ${close.best.name}` }).click()
      await row.getByText(`Linked to ${close.best.name}`).waitFor({ timeout: 30_000 })
      expect((await waiting()).map(n => n.id)).not.toContain(close.id)
      expect(await number()).toBe(before.length - 1)
      // the tabs say what the sidebar says
      expect(await page.locator('.names-tabs button').allTextContents()).toEqual([`All ${before.length - 1}`, `PDF authors ${before.length - 1}`])
      // (changes wait for Update the pages, as other changes do)

      // another is made into a new identity under the name typed
      const other = before.find(n => n.id !== close.id)!
      const second = page.locator('.names-grid .row', { hasText: other.name }).first()
      await page.locator('#said', { hasText: 'is matched' }).waitFor()
      await second.getByLabel(`Identity for ${other.name}`).fill('Seguros Silva')
      await second.getByRole('button', { name: 'Create “Seguros Silva” as a new identity' }).click()
      await second.getByText('New identity: Seguros Silva').waitFor({ timeout: 30_000 })
      const people = ((await running.rpc('people.list')).result.people as { name: string }[]).map(p => p.name)
      expect(people).toContain('Seguros Silva')
      expect(await number()).toBe(before.length - 2)
      expect(Number((await needs.textContent())!.replace(/\D/g, ''))).toBe(before.length - 2)

      // undo puts it back among those waiting
      await second.getByRole('button', { name: 'Undo' }).click()
      await second.getByLabel(`Identity for ${other.name}`).waitFor({ timeout: 30_000 })
      expect((await waiting()).map(n => n.id)).toContain(other.id)
      expect(await number()).toBe(before.length - 1)
    } finally {
      await browser.close()
    }
  })

  it('shows a name found in PDFs as an Unrecognized tile, named like any handle', async () => {
    const before = await waiting()
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/index.html`)
      await page.locator('.sidebar a[data-view="unrecognized"]').click()
      await page.getByRole('heading', { name: 'Unrecognized' }).waitFor()
      // every PDF name waiting is a tile here, with its documents counted, and a page of its own
      const tiles = page.locator('#people .cell:visible')
      expect(await tiles.count()).toBeGreaterThanOrEqual(before.length)
      const target = before[before.length - 1]
      const tile = page.locator('#people .cell:visible', { hasText: target.name }).first()
      expect(await tile.locator('.meta').textContent()).toMatch(/^\d+ items? · \d{4}/)
      const href = await tile.locator('a.tile').getAttribute('href')
      expect(href).toContain('People/')
      // naming it matches the name (and makes the identity), as naming a number does
      await tile.hover()
      const field = tile.getByRole('combobox', { name: 'Name for this person' })
      await field.fill('Named From A PDF')
      await tile.getByRole('button', { name: 'Apply' }).click()
      await expect.poll(async () => ((await running.rpc('people.list')).result.people as { name: string }[]).map(p => p.name), { timeout: 30_000 }).toContain('Named From A PDF')
      const names = (await running.rpc('identities.names', { every: true })).result.names as { id: number; status: string }[]
      expect(names.find(n => n.id === target.id)!.status).toBe('matched')
      // a name still waiting can't be deleted as if it were a conversation: it says where to go
      const waitingTile = page.locator('#people .cell:visible').first()
      await waitingTile.locator('a.tile').click()  // (in Unrecognized, a click selects)
      await page.keyboard.press('Delete')
      await page.locator('#said', { hasText: "can't be deleted" }).waitFor({ timeout: 10_000 })
    } finally {
      await browser.close()
    }
  })

  it('matches all that have a suggestion, asks first, and each can be undone', async () => {
    // an identity the first waiting name is the same as but for a company suffix, and one that the second
    // is only close to (its first word)
    const waitingNow = await waiting()
    const [one, two] = [waitingNow[0], waitingNow[1]]
    expect((await running.rpc('people.link', { service: 'WhatsApp', identifier: 'sure-' + one.id, person: `${one.name} SA` })).ok).toBe(true)
    expect((await running.rpc('people.link', { service: 'WhatsApp', identifier: 'close-' + two.id, person: two.name.split(' ')[0] })).ok).toBe(true)
    const before = await waiting()
    const sure = before.filter(n => n.best && n.best.sure)
    const close = before.filter(n => n.best && !n.best.sure)
    expect(sure.map(n => n.name)).toContain(one.name)
    expect(close.map(n => n.name)).toContain(two.name)
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/index.html`)
      await page.locator('.sidebar a[data-view="names"]').click()
      await page.locator('.names-grid .row').first().waitFor()
      const button = page.getByRole('button', { name: /^Match all that have a suggestion/ })
      expect(await button.textContent()).toContain(`(${sure.length})`)
      // it asks first, saying how many; Cancel changes nothing
      await button.click()
      const dialog = page.locator('dialog[open]')
      await dialog.getByRole('heading', { name: new RegExp(`Match ${sure.length} name`) }).waitFor()
      await dialog.getByRole('button', { name: 'Cancel' }).click()
      expect((await waiting()).length).toBe(before.length)
      // then it matches only the sure ones, one count everywhere, each row with its decision and Undo
      await button.click()
      await page.locator('dialog[open]').getByRole('button', { name: 'Match', exact: true }).click()
      await page.locator('.names-grid .row.decided').first().waitFor({ timeout: 30_000 }).catch(async (e: Error) => { throw new Error(`said: ${await page.locator('#said').textContent()}\n${e.message}`) })
      const after = await waiting()
      expect(after.length).toBe(before.length - sure.length)
      expect(after.map(n => n.name)).toContain(two.name)  // close is never matched
      expect(await page.locator('.names-grid .row.decided').count()).toBe(sure.length)
      expect(await page.locator('.sidebar a[data-view="names"] .n').textContent()).toContain(String(after.length))
      expect(await page.locator('.names-sure').isHidden()).toBe(true)  // none left to match
      const row = page.locator('.names-grid .row.decided').first()
      await row.getByRole('button', { name: 'Undo' }).click()
      await page.getByRole('button', { name: /^Match all that have a suggestion \(1\)/ }).waitFor({ timeout: 30_000 })
    } finally {
      await browser.close()
    }
  })

  it('shows a name\'s first document over the page, to confirm the match from', async () => {
    const waitingNow = await waiting()
    const target = waitingNow[0]
    const word = target.name.split(' ')[0] + ' Peek'
    expect((await running.rpc('people.link', { service: 'WhatsApp', identifier: 'peek-' + target.id, person: word })).ok).toBe(true)
    const fresh = (await waiting()).find(n => n.id === target.id)!
    expect(fresh.first_document.file_path).toMatch(/\.pdf$/)
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      const refused: string[] = []
      page.on('console', (m: any) => { if (/Content Security Policy|Refused to/i.test(m.text())) refused.push(m.text()) })
      await page.goto(`${running.base}/box/index.html`)
      await page.locator('.sidebar a[data-view="names"]').click()
      const row = page.locator('.names-grid .row', { hasText: fresh.name }).first()
      await row.waitFor()
      await row.getByRole('link', { name: 'View a document' }).click()
      const overlay = page.locator('dialog.names-peek[open]')
      await overlay.waitFor()
      expect(await overlay.locator('iframe').getAttribute('src')).toContain('.pdf')
      await page.waitForTimeout(800)
      expect(refused).toEqual([])  // (the box's policy lets its own PDF be framed)
      expect(await overlay.locator('.what').textContent()).toContain(fresh.name)
      // closing changes nothing
      await overlay.getByRole('button', { name: 'Close' }).click()
      await page.locator('dialog.names-peek[open]').waitFor({ state: 'detached' })
      expect((await waiting()).some(n => n.id === fresh.id)).toBe(true)
      // opened again, the best match is confirmed from the overlay
      await row.getByRole('link', { name: 'View a document' }).click()
      const best = fresh.best
      expect(best).toBeTruthy()
      await overlay.getByRole('button', { name: `Match ${best.name}` }).click()
      await row.locator('.decision').waitFor({ timeout: 30_000 })
      expect((await waiting()).some(n => n.id === fresh.id)).toBe(false)
      // a decided row can still be looked at, with nothing left to confirm
      await row.getByRole('link', { name: 'View a document' }).click()
      await overlay.waitFor()
      expect(await overlay.locator('.confirm').isHidden()).toBe(true)
      await page.keyboard.press('Escape')
    } finally {
      await browser.close()
    }
  })

  it('does not show the view, its entry or its Needs row from disk', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage()
      await page.goto(pathToFileURL(join(box, 'index.html')).href)
      await page.locator('.sidebar a[data-view="dashboard"]').waitFor()
      expect(await page.locator('.sidebar a[data-view="names"]').isVisible()).toBe(false)
      expect(await page.locator('#overview .row', { hasText: 'Names to match' }).isVisible()).toBe(false)
      await page.goto(pathToFileURL(join(box, 'index.html')).href + '#names')
      await page.reload()  // (a link to it, from disk, lands on All)
      await page.getByRole('heading', { name: 'All people', level: 1 }).waitFor()
    } finally {
      await browser.close()
    }
  })

  it('ungroups the documents of names found in PDFs, from Unrecognized, and says what it does first', async () => {
    const docs = async () => (await running.rpc('documents.list', {})).result.documents as { author: string | null }[]
    const waitingNow = await waiting()
    expect(waitingNow.length).toBeGreaterThan(0)
    const target = waitingNow[0]
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/index.html`)
      await page.locator('.sidebar a[data-view="unrecognized"]').click()
      await page.getByRole('heading', { name: 'Unrecognized' }).waitFor()
      expect(await page.locator('#ungroup').isVisible()).toBe(false)  // (nothing chosen)
      const tile = page.locator('#people .cell:visible', { hasText: target.name }).first()
      const documents = Number(await tile.locator('a.tile').getAttribute('data-documents'))
      expect(documents).toBeGreaterThan(0)
      await tile.locator('a.tile').click()  // (in Unrecognized, a click selects)
      await page.locator('#ungroup').waitFor()
      const before = (await docs()).filter(d => d.author === target.name).length
      expect(before).toBe(documents)
      await page.locator('#ungroup').click()
      const dialog = page.locator('dialog.confirm')
      await dialog.getByText(new RegExp(`${documents} documents? will have no author`)).waitFor()
      await dialog.getByRole('button', { name: 'Cancel' }).click()
      expect((await docs()).filter(d => d.author === target.name).length).toBe(before)  // (cancelled: nothing changed)
      await page.locator('#ungroup').click()
      await dialog.getByRole('button', { name: 'Ungroup', exact: true }).click()
      await page.locator('#said', { hasText: 'ungrouped' }).waitFor({ timeout: 30_000 })
      expect((await docs()).filter(d => d.author === target.name).length).toBe(0)
      expect((await waiting()).some(n => n.id === target.id)).toBe(false)  // (the name is forgotten)
    } finally {
      await browser.close()
    }
  })
})
