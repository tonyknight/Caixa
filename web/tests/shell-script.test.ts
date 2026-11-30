// @vitest-environment jsdom
// The shell's script (InterfaceUpdates, ticket 20261130-07): a section's data loaded in pieces,
// served (fetch) or from disk (script tags), and a virtual list that keeps few rows in the page.
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const repository = join(__dirname, '..', '..')
const SCRIPT = readFileSync(join(repository, 'caixa', 'shell', 'templates', 'shell.js'), 'utf8')

const piece = (key: string, n: number, of: number, rows: unknown[]) =>
  `Caixa.piece(${JSON.stringify({ key, n, of, rows })});\n`

declare global { interface Window { Caixa: any } }

beforeEach(() => {
  document.body.innerHTML = '<main class="shell-main"><h1>Snapshots</h1></main>'
  ;(0, eval)(SCRIPT)
})

describe('Caixa.load', () => {
  it('served: fetches the pieces and gives their rows in order', async () => {
    const texts: Record<string, string> = {
      '.data/rows-1.js': piece('rows', 1, 3, [1, 2]),
      '.data/rows-2.js': piece('rows', 2, 3, [3]),
      '.data/rows-3.js': piece('rows', 3, 3, [4, 5]),
    }
    vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: true, text: async () => texts[url] })))
    window.Caixa.served = () => true
    expect(await window.Caixa.load('rows', Object.keys(texts))).toEqual([1, 2, 3, 4, 5])
  })

  it('names a piece it cannot read, and still gives the others', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => url.endsWith('2.js')
      ? { ok: false, status: 404, text: async () => '' }
      : { ok: true, text: async () => piece('rows', 1, 2, ['a']) }))
    window.Caixa.served = () => true
    expect(await window.Caixa.load('rows', ['.data/rows-1.js', '.data/rows-2.js'])).toEqual(['a'])
    expect(document.querySelector('.shell-problem')?.textContent).toContain('rows-2.js')
  })

  it('from disk: each piece arrives through Caixa.piece as its script runs', async () => {
    window.Caixa.served = () => false
    window.Caixa.inject = (src: string) => {
      const n = Number(src.match(/-(\d+)\.js$/)![1])
      setTimeout(() => window.Caixa.piece({ key: 'rows', n, of: 2, rows: [`row ${n}`] }), 2 - n)
    }
    expect(await window.Caixa.load('rows', ['.data/rows-1.js', '.data/rows-2.js'])).toEqual(['row 1', 'row 2'])
  })
})

describe('Caixa.list', () => {
  it('keeps at most 500 rows in the page, and draws where it is scrolled to', () => {
    const container = document.createElement('div')
    document.body.appendChild(container)
    const rows = Array.from({ length: 10_000 }, (_, n) => `Row ${n}`)
    const draw = (row: string) => { const el = document.createElement('div'); el.textContent = row; return el }
    window.Caixa.list(container, rows, draw, 32)
    const shown = () => Array.from(container.querySelectorAll('[data-index]')).map(el => Number(el.getAttribute('data-index')))
    expect(shown().length).toBeGreaterThan(0)
    expect(shown().length).toBeLessThanOrEqual(500)
    expect(shown()[0]).toBe(0)
    container.scrollTop = 5000 * 32
    container.dispatchEvent(new Event('scroll'))
    expect(shown()).toContain(5000)
    expect(shown().length).toBeLessThanOrEqual(500)
  })
})

describe('dropping identities on a category (ticket 20261130-09)', () => {
  const sidebar = '<nav class="shell-nav"><a href="People/People.html#family" data-category="family" data-section="family">Family</a>' +
    '<a href="People/People.html#sub-12" data-category="family" data-sub="12" data-section="sub-12">Cousins</a>' +
    '<a href="People/People.html#unassigned" data-category="" data-section="unassigned">Unassigned</a></nav><main class="shell-main"></main>'

  const drop = (link: Element, ids: number[]) => {
    const event = new Event('drop', { bubbles: true, cancelable: true })
    Object.defineProperty(event, 'dataTransfer', { value: {
      types: ['application/x-caixa-identities'],
      getData: (type: string) => type === 'application/x-caixa-identities' ? JSON.stringify(ids) : '',
    } })
    link.dispatchEvent(event)
    return event
  }

  beforeEach(() => {
    document.body.innerHTML = sidebar
    ;(0, eval)(SCRIPT)
  })

  it('served: a drop sorts the identities into that subcategory', async () => {
    const calls: any[] = []
    vi.stubGlobal('fetch', vi.fn(async (_url: string, init: any) => {
      calls.push(JSON.parse(init.body))
      return { ok: true, json: async () => ({ ok: true, result: {} }) }
    }))
    window.Caixa.served = () => true
    const event = drop(document.querySelector('[data-sub="12"]')!, [3, 7])
    expect(event.defaultPrevented).toBe(true)
    await new Promise(resolve => setTimeout(resolve, 0))
    expect(calls).toEqual([{ method: 'people.categorize', params: { people: [3, 7], category: 'family', subcategory: 12 } }])
  })

  it('served: a drop on Unassigned takes them out of every category', async () => {
    const calls: any[] = []
    vi.stubGlobal('fetch', vi.fn(async (_url: string, init: any) => {
      calls.push(JSON.parse(init.body))
      return { ok: true, json: async () => ({ ok: true, result: {} }) }
    }))
    window.Caixa.served = () => true
    drop(document.querySelector('[data-section="unassigned"]')!, [5])
    await new Promise(resolve => setTimeout(resolve, 0))
    expect(calls[0].params).toEqual({ people: [5], category: null, subcategory: null })
  })

  it('from disk: a drop does nothing', () => {
    const fetching = vi.fn()
    vi.stubGlobal('fetch', fetching)
    window.Caixa.served = () => false
    const event = drop(document.querySelector('[data-section="family"]')!, [3])
    expect(event.defaultPrevented).toBe(false)
    expect(fetching).not.toHaveBeenCalled()
  })
})

describe("Needs you's buttons (ticket 20261130-10)", () => {
  beforeEach(() => {
    document.body.innerHTML = '<main class="shell-main"><a class="pill" href="#" data-served hidden>Match</a></main>'
  })

  it('served: they are shown', () => {
    ;(0, eval)(SCRIPT)
    window.Caixa.served = () => true
    window.Caixa.reveal()
    expect((document.querySelector('[data-served]') as HTMLElement).hidden).toBe(false)
  })

  it('from disk: they stay hidden', () => {
    ;(0, eval)(SCRIPT)
    document.body.innerHTML = '<main class="shell-main"><a class="pill" href="#" data-served hidden>Match</a></main>'
    window.Caixa.served = () => false
    window.Caixa.reveal()
    expect((document.querySelector('[data-served]') as HTMLElement).hidden).toBe(true)
  })
})

describe('Caixa.identities (ticket 20261130-11)', () => {
  const page = '<main class="shell-main"><h1>All</h1><div class="identities" data-pieces=\'[]\' data-subs=\'{"12": null, "13": 12}\'>' +
    '<p class="identities-count"></p><input type="search" class="identities-filter">' +
    '<span class="identities-kinds"><button data-kind="">All kinds</button><button data-kind="business">Businesses</button></span>' +
    '<span class="identities-sort"><button data-sort="name">Name</button><button data-sort="items">Most items</button></span>' +
    '<nav class="identities-letters"><button data-letter="M">M</button></nav>' +
    '<div class="identities-tiles"></div><ol class="identities-first"></ol></div></main>'
  const categories = ['family', 'friends', 'business', '', 'unrecognized']
  const rows = Array.from({ length: 5000 }, (_, n) => ({
    i: n, n: `${String.fromCharCode(65 + (n % 26))}name ${String(n).padStart(4, '0')}`,
    k: n % 7 === 0 ? 'business' : 'person', c: categories[n % 5], s: n === 5 ? 12 : n === 10 ? 13 : null,
    t: n % 97, y: [2000 + (n % 20), 2005 + (n % 20)], a: n === 42 ? ['secret.handle@example.com'] : [],
    h: `N${n}/N${n}.html`,
  }))

  const start = (hash: string) => {
    document.body.innerHTML = page
    window.location.hash = hash
    ;(0, eval)(SCRIPT)
    return window.Caixa.identities(document.querySelector('.identities'), rows)
  }

  it("a category's view, and a subcategory's with its own subcategories", () => {
    expect(start('#family').shown().every((r: any) => r.c === 'family')).toBe(true)
    expect(start('#sub-12').shown().map((r: any) => r.i).sort()).toEqual([10, 5])
  })

  it('All leaves out the unrecognized; Unrecognized shows only them', () => {
    expect(start('#all').shown().some((r: any) => r.c === 'unrecognized')).toBe(false)
    expect(start('#unrecognized').shown().every((r: any) => r.c === 'unrecognized')).toBe(true)
  })

  it('the filter finds an alias, the kind keeps businesses, and the sort puts the busiest first', () => {
    const view = start('#all')
    const filter = document.querySelector('.identities-filter') as HTMLInputElement
    filter.value = 'SECRET.handle'
    filter.dispatchEvent(new Event('input'))
    expect(view.shown().map((r: any) => r.i)).toEqual([42])
    filter.value = ''
    filter.dispatchEvent(new Event('input'))
    ;(document.querySelector('[data-kind="business"]') as HTMLElement).click()
    expect(view.shown().every((r: any) => r.k === 'business')).toBe(true)
    ;(document.querySelector('[data-sort="items"]') as HTMLElement).click()
    const counts = view.shown().map((r: any) => r.t)
    expect(counts).toEqual([...counts].sort((a: number, b: number) => b - a))
  })

  it('a letter scrolls to its first name, and few tiles are in the page', () => {
    const view = start('#all')
    expect(document.querySelectorAll('.tile').length).toBeGreaterThan(0)
    expect(document.querySelectorAll('.tile').length).toBeLessThanOrEqual(500)
    ;(document.querySelector('[data-letter="M"]') as HTMLElement).click()
    const tiles = document.querySelector('.identities-tiles') as HTMLElement
    expect(tiles.scrollTop).toBeGreaterThan(0)
    expect(Array.from(document.querySelectorAll('.tile .name')).some(el => el.textContent!.startsWith('M'))).toBe(true)
    expect(view.shown().length).toBeGreaterThan(2000)
  })
})
