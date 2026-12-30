// How fast the reader of the notes is with 10,000 of them, from the folder (Istanbul/Obsidian, R14). Run when asked for: `SLOW=1`.
import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { playwright, repository } from './e2e-support.ts'

const run = process.env.SLOW && playwright() ? describe : describe.skip

run('10,000 notes', () => {
  const work = mkdtempSync(join(tmpdir(), 'caixa-many-notes-'))
  const address = pathToFileURL(join(work, 'Obsidian', 'index.html')).href
  let browser: any
  beforeAll(async () => {
    execFileSync('python', ['tests/fixtures/note_reader.py', work, 'large'], { cwd: repository, env: { ...process.env, PYTHONPATH: repository } })
    browser = await playwright()!.chromium.launch()
  }, 180_000)
  afterAll(async () => { await browser?.close(); rmSync(work, { recursive: true, force: true }) })

  /** The middle one of several measurements, in seconds. */
  const middle = (all: number[]) => [...all].sort((a, b) => a - b)[Math.floor(all.length / 2)]! / 1000

  it('opens quickly, and so does each note', async () => {
    const opening: number[] = [], first: number[] = [], again: number[] = []
    for (let i = 0; i < 5; i++) {
      const page = await browser.newPage()
      await page.goto(address)
      opening.push(await page.evaluate(`reader.ready.then(() => new Promise(done => requestAnimationFrame(() => setTimeout(() => done(performance.now())))))`))
      const times = await page.evaluate(`(async () => {
        const { vault } = reader.shown, times = { first: [], again: [] }, had = new Set()
        const open = async number => {
          const began = performance.now()
          location.hash = vault.address(number)
          while (reader.shown.number !== number) await new Promise(done => setTimeout(done))
          await new Promise(done => requestAnimationFrame(() => setTimeout(done)))
          return performance.now() - began
        }
        for (const number of [40, 41, 42, 43, 3000, 3001, 9990, 9991, 41, 3000]) {
          times[had.has(vault.piece(number)) ? 'again' : 'first'].push(await open(number))
          had.add(vault.piece(number))
        }
        return times
      })()`)
      first.push(...times.first)
      again.push(...times.again)
      await page.close()
    }
    const took = { opening: middle(opening), first: middle(first), again: middle(again), slowest: Math.max(...first, ...again) / 1000 }
    console.log('seconds:', JSON.stringify(took))
    expect(took.opening).toBeLessThan(1)
    expect(took.first).toBeLessThan(0.3)
    expect(took.again).toBeLessThan(0.1)
  }, 120_000)

  it('finds titles with each key, and words soon after', async () => {
    const titles: number[] = [], first: number[] = [], again: number[] = []
    for (let i = 0; i < 3; i++) {
      const page = await browser.newPage()
      await page.goto(address)
      const times = await page.evaluate(`(async () => {
        await reader.ready
        await new Promise(done => setTimeout(done, 500))
        const input = document.querySelector('.find input'), times = { titles: [], first: 0, again: [] }
        const painted = () => new Promise(done => requestAnimationFrame(() => setTimeout(done)))
        const type = async (typed, whole) => {
          const began = performance.now()
          input.value = typed
          input.dispatchEvent(new Event('input'))
          while (reader.shown.find !== typed || (whole && !reader.shown.whole)) await new Promise(done => setTimeout(done))
          await painted()
          return performance.now() - began
        }
        times.titles.push(await type('n', false))
        times.first = await type('no', true)
        for (const typed of ['not', 'note', 'note 1', 'note 12', 'the', 'the boat', 'xyzzy', 'tag:boat the', 'year:2020-2023 lake', '"of the"']) times.again.push(await type(typed, true))
        times.found = document.querySelector('.middle h1').textContent
        return times
      })()`)
      titles.push(...times.titles)
      first.push(times.first)
      again.push(...times.again)
      await page.close()
    }
    const took = { titles: middle(titles), first: middle(first), again: middle(again), slowest: Math.max(...again) / 1000 }
    console.log('seconds:', JSON.stringify(took))
    expect(took.titles).toBeLessThan(0.05)
    expect(took.first).toBeLessThan(1)
    expect(took.again).toBeLessThan(0.1)
  }, 120_000)
})
