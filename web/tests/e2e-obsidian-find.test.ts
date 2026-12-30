// Finding notes, their tags, and the calendar, in a real browser from the folder (Istanbul/Obsidian, D32).
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { openNotes, reader } from './e2e-obsidian-support.ts'
import { playwright, shot } from './e2e-support.ts'

const run = playwright() ? describe : describe.skip

run('finding notes', () => {
  const work = mkdtempSync(join(tmpdir(), 'caixa-find-notes-'))
  let browser: any, one = '', nested = '', hostile = ''
  beforeAll(async () => {
    one = reader(join(work, 'one'), 'small')
    nested = reader(join(work, 'nested'), 'nested')
    hostile = reader(join(work, 'two'), 'hostile')
    browser = await playwright()!.chromium.launch()
  }, 60_000)
  afterAll(async () => { await browser?.close(); rmSync(work, { recursive: true, force: true }) })
  const open = (address: string, work: (page: any) => Promise<void>, look: object = {}) => openNotes(browser, address, work, look)

  /** Wait until this search is what is shown; `whole`: with the words of the notes. */
  const shows = (page: any, words: string, whole = false) =>
    expect.poll(() => page.evaluate('[reader.shown.find, reader.shown.whole]'), { timeout: 5_000 }).toEqual([words, whole ? true : expect.any(Boolean)])

  /** Search, and wait until the words of the notes were looked through too. */
  async function search(page: any, words: string) {
    await page.locator('.find input').fill(words)
    await shows(page, words, !/^(tag|folder|year):\S*$/.test(words))
  }
  const found = async (page: any): Promise<string[]> => page.locator('.results strong').allInnerTexts()
  const heading = (page: any) => page.locator('.middle h1').innerText()

  it('finds titles and aliases, then words, and shows the lines that have them', () => open(one, async page => {
    await search(page, 'boat')
    expect((await found(page)).slice(0, 2)).toEqual(['Boat', 'Boat'])
    expect(await page.locator('.middle > h2').allInnerTexts()).toEqual(['By name', 'In the text'])
    const said = page.locator('.results').nth(1)
    expect((await said.locator('strong').allInnerTexts()).sort()).toEqual(['2020-08-21', 'Everything', 'Lake'])
    expect(await said.locator('li', { hasText: '2020-08-21' }).innerText()).toContain('Out with Boat today. #journal')
    expect(await said.locator('li', { hasText: '2020-08-21' }).locator('mark').allInnerTexts()).toEqual(['Boat'])
    await search(page, 'mum')
    expect(await found(page)).toEqual(['Ana Cruz', 'Lake'])
    expect(await page.locator('.results').first().innerText()).toContain('also called Mum')
    // several words, in any order and place; letters without their accents; in quotes, belonging together
    await search(page, 'SUMMER sails')
    expect(await found(page)).toEqual(['Boat'])
    expect(await page.locator('.results p').allInnerTexts()).toEqual(['The boat is on the lake all summer.', 'Sails'])
    await search(page, 'agua')
    expect(await found(page)).toEqual(['Água', 'Letter', 'Everything']) // (the last has it as a tag)
    expect((await page.locator('.results p mark').allInnerTexts()).map((word: string) => word.normalize('NFC'))).toEqual(['Água', 'agua', 'Água'])
    await search(page, '"all summer"')
    expect(await found(page)).toEqual(['Boat'])
    await search(page, '"summer all"')
    expect(await heading(page)).toBe('Nothing found')
    expect(await page.getByRole('status').textContent()).toBe('Nothing found')
    // what is no text of a note: its marks, its comments, where its links lead
    for (const words of ['northis', 'example.org', 'data-link', 'nbsp', '1484', 'compressed-json']) {
      await search(page, words)
      expect(await found(page), words).toEqual([])
    }
    await search(page, 'b[lake]')
    expect(await found(page)).toEqual(['Everything'])
  }))

  it('narrows by tag, folder and year, and says what there is when there is none', () => open(one, async page => {
    await search(page, 'tag:boat')
    expect((await found(page)).sort()).toEqual(['Boat', 'Everything', 'Lake', 'Windows'])
    await search(page, 'rope #BOAT')
    expect(await found(page)).toEqual(['Boat'])
    await search(page, 'tag:lake')
    expect((await found(page)).sort()).toEqual(['Boat', 'Lake'])
    await search(page, 'tag:lake/swimming')
    expect(await found(page)).toEqual(['Lake'])
    await search(page, 'folder:projects')
    expect(await found(page)).toEqual(['Boat', 'Boat'])
    await search(page, 'folder:Old/Projects')
    expect(await found(page)).toEqual(['Boat'])
    await search(page, 'year:2020-2021 folder:projects')
    expect(await found(page)).toEqual(['Boat'])
    await search(page, 'year:..2020')
    expect(await found(page)).toEqual(['Boat']) // (the others are dated by their files here)
    await search(page, 'year:abc')
    expect(await page.locator('.middle').innerText()).toContain('A year is written year:2020, and several year:2020-2023.')
    await search(page, 'folder:pro')
    expect(await page.locator('.middle').innerText()).toMatch(/^Nothing found\s+There is no folder called pro\./)
    await page.locator('.middle').getByRole('link', { name: 'Projects', exact: true }).click()
    await expect.poll(() => page.locator('.find input').inputValue()).toBe('folder:Projects')
    await expect.poll(() => found(page)).toEqual(['Boat', 'Boat'])
    await search(page, 'tag:')
    expect(await heading(page)).toBe('Search')
  }))

  it('goes by keyboard, and comes back to where one was', () => open(one + '#vault=My%20Vault&note=Letter', async page => {
    await page.keyboard.press('/')
    await page.keyboard.type('lake')
    await shows(page, 'lake', true)
    const all = await found(page)
    await page.keyboard.press('ArrowDown')
    await page.keyboard.press('ArrowDown')
    expect(await page.evaluate(() => document.activeElement!.querySelector('strong')!.textContent)).toBe(all[1])
    await page.keyboard.press('Enter')
    await page.waitForFunction((name: string) => document.querySelector('.middle .title')?.textContent === name, all[1])
    expect(await page.locator('.find input').inputValue()).toBe('')
    await page.goBack()
    await expect.poll(() => found(page)).toEqual(all)
    expect(await page.locator('.find input').inputValue()).toBe('lake')
    await page.keyboard.press('/')
    await page.keyboard.press('Escape') // the whole search was one step
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Letter')
    await page.keyboard.press('/')
    await page.keyboard.type('three l')
    await expect.poll(() => found(page)).toContain('Three laws')
    await page.keyboard.press('Enter')
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Three laws')
    await page.reload()
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === 'Three laws')
  }))

  it('lists the first of many, and the others when asked', () => open(nested, async page => {
    await search(page, 'five')
    expect(await page.locator('.results').nth(1).locator('strong').count()).toBe(50)
    await page.locator('.results').nth(1).getByRole('button', { name: /more$/ }).click()
    expect(await page.locator('.results').nth(1).locator('strong').count()).toBe(100)
  }))

  it('lists the tags, those within others under them, and each leads to its notes', () => open(one, async page => {
    await page.locator('.side').getByRole('link', { name: /^Tags/ }).click()
    await page.getByRole('heading', { name: 'Tags' }).waitFor()
    const all = (await page.locator('.tags a').allInnerTexts()).map((said: string) => said.replace(/\s+/g, ' '))
    expect(all).toEqual(expect.arrayContaining(['#boat 4', '#boat/repairs 1', '#journal 2', '#lake 2', '#lake/house 1', '#lake/swimming 1']))
    expect(all.indexOf('#boat/repairs 1')).toBe(all.indexOf('#boat 4') + 1)
    expect(await page.locator('.side [data-list=tags]').getAttribute('aria-current')).toBe('page')
    for (const entry of await page.locator('.tags a').all()) {
      const [name, many] = (await entry.innerText()).split(/\s+/)
      await entry.click()
      await shows(page, `tag:${name!.slice(1)}`)
      expect((await found(page)).length, name).toBe(Number(many))
      await page.goBack()
      await page.getByRole('heading', { name: 'Tags' }).waitFor()
    }
    await page.goto(one + '#vault=My%20Vault&note=Trips/Lake')
    await page.locator('.content [data-tag]', { hasText: '#lake/swimming' }).click()
    await expect.poll(() => found(page)).toEqual(['Lake'])
    await page.goBack()
    await page.locator('.said .tag', { hasText: '#boat' }).click()
    await expect.poll(() => page.locator('.find input').inputValue()).toBe('tag:boat')
  }))

  it('shows the days that have a daily note', () => open(one, async page => {
    await page.locator('.side').getByRole('link', { name: 'Calendar 2' }).click()
    await page.getByRole('heading', { name: 'Calendar' }).waitFor()
    expect(await page.locator('.month caption').allInnerTexts()).toEqual('January February March April May June July August September October November December'.split(' '))
    expect(await page.locator('.month a').evaluateAll((all: Element[]) => all.map(one => one.getAttribute('aria-label')))).toEqual(['21 August 2020', '22 August 2020'])
    const august = page.locator('.month').nth(7)
    expect(await august.locator('thead').innerText()).toMatch(/^Su\s+Mo/) // (as in the United States, where this browser is)
    expect((await august.locator('tbody tr').first().innerText()).trim()).toBe('1') // (a Saturday)
    expect(await august.locator('tbody td').count()).toBe(42)
    await august.getByRole('link', { name: '22 August 2020' }).click()
    await page.waitForFunction(() => document.querySelector('.middle .title')?.textContent === '2020-08-22')
  }))

  it('begins the week with Monday where that is so', () => open(one + '#vault=My%20Vault&show=calendar', async page => {
    expect(await page.locator('.month thead').nth(7).innerText()).toMatch(/^Mo\s+Tu/)
    expect((await page.locator('.month').nth(7).locator('tbody tr').first().innerText()).trim().split(/\s+/)).toEqual(['1', '2'])
  }, { locale: 'en-GB' }))

  it('shows what hostile notes say as text, and nothing of it runs', () => open(hostile, async page => {
    for (const words of ['script', 'attacker', 'onerror', 'img', '<', 'a']) {
      await search(page, words)
      expect(await page.locator('.middle :is(script, img, iframe, form, [onclick], [onerror])').count(), words).toBe(0)
    }
    expect(await page.evaluate(() => (window as any).ran)).toBeUndefined()
  }))

  it('looks as it should', async () => {
    for (const colorScheme of ['light', 'dark']) await open(one, async page => {
      await search(page, 'lake')
      await shot(page, `obsidian-found-${colorScheme}`)
      await page.goto(one + '#vault=My%20Vault&show=tags')
      await page.locator('.tags').waitFor()
      await shot(page, `obsidian-tags-${colorScheme}`)
      await page.goto(one + '#vault=My%20Vault&show=calendar')
      await page.locator('.months').waitFor()
      await shot(page, `obsidian-calendar-${colorScheme}`)
    }, { colorScheme, viewport: { width: 1200, height: 900 } })
    await open(one, async page => {
      await search(page, 'lake')
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
      await shot(page, 'obsidian-found-phone')
      for (const list of ['tags', 'calendar']) {
        await page.goto(one + `#vault=My%20Vault&show=${list}`)
        await page.locator(list === 'tags' ? '.tags' : '.months').waitFor()
        expect(await page.evaluate(() => document.documentElement.scrollWidth), list).toBe(390)
      }
    }, { viewport: { width: 390, height: 844 } })
  })
})
