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
    expect(calls.filter(c => c.method !== 'pages.pending')).toEqual([{ method: 'people.categorize', params: { people: [3, 7], category: 'family', subcategory: 12 } }])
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

describe('Caixa.authoring (ticket 20261130-12)', () => {
  const tools = '<div class="identities-authoring" data-served hidden><span class="picked"></span>' +
    '<button data-move="business">Business</button><button data-move="">None</button>' +
    '<button data-set-kind="organization">Organization</button>' +
    '<button data-act="rename">Rename</button><button data-act="merge">Merge</button>' +
    '<button data-act="delete">Delete</button><button data-act="name">Name…</button></div>' +
    '<div class="workbar" data-served hidden><span class="what"></span><button class="update">Update the pages</button></div>'
  const page = '<nav class="shell-nav"><a href="People/People.html#family" data-category="family" data-section="family">Family</a>' +
    '<button class="sub-add" data-category="family" data-parent="" data-served hidden>+</button></nav>' +
    '<main class="shell-main"><div class="identities" data-pieces=\'[]\' data-subs=\'{}\'>' + tools +
    '<p class="identities-count"></p><div class="identities-tiles"></div></div></main>'
  const rows = [
    { i: 1, n: 'Ana Costa', k: 'person', c: '', s: null, t: 9, y: [], a: [], h: 'A/A.html' },
    { i: 2, n: 'Banco Atl', k: 'person', c: '', s: null, t: 5, y: [], a: [], h: 'B/B.html' },
    { i: 3, n: 'Banco Atlântico', k: 'business', c: '', s: null, t: 4, y: [], a: [], h: 'C/C.html' },
    { i: null, n: '+351912000418', k: 'person', c: 'unrecognized', s: null, t: 3, y: [], a: [], h: null,
      x: { service: 'WhatsApp', identifier: '+351912000418' } },
  ]
  let calls: any[]

  const start = (hash = '#all') => {
    document.body.innerHTML = page
    window.location.hash = hash
    calls = []
    vi.stubGlobal('fetch', vi.fn(async (_url: string, init: any) => {
      const call = JSON.parse(init.body)
      calls.push(call)
      const result = call.method === 'pages.pending' ? { changes: 1, scope: 'index' } : {}
      return { ok: true, json: async () => ({ ok: true, result }) }
    }))
    ;(0, eval)(SCRIPT)
    window.Caixa.served = () => true
    const view = window.Caixa.identities(document.querySelector('.identities'), rows)
    return window.Caixa.authoring(view, document.querySelector('.identities'))
  }
  const tile = (name: string) => Array.from(document.querySelectorAll('.tile')).find(el => el.querySelector('.name')!.textContent === name) as HTMLElement
  const pick = (name: string, how: object = { metaKey: true }) => tile(name).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ...how }))
  const settle = () => new Promise(resolve => setTimeout(resolve, 0))
  const made = (method: string) => calls.filter(c => c.method === method).map(c => c.params)

  it('selects with ⌘ and Shift, and moves, sets the kind and renames', async () => {
    const authoring = start()
    pick('Ana Costa')
    pick('Banco Atlântico', { shiftKey: true })
    expect(authoring.selected().sort()).toEqual([1, 2, 3])
    ;(document.querySelector('[data-move="business"]') as HTMLElement).click()
    await settle()
    expect(made('people.categorize')).toEqual([{ people: [1, 2, 3], category: 'business', subcategory: null }])
    ;(document.querySelector('[data-set-kind="organization"]') as HTMLElement).click()
    await settle()
    expect(made('people.kind')).toEqual([{ people: [1, 2, 3], kind: 'organization' }])
    pick('Ana Costa', {})  // a plain click on a selected tile while selecting: just it
    authoring.clear(); pick('Ana Costa')
    vi.stubGlobal('prompt', () => 'Ana Maria Costa')
    ;(document.querySelector('[data-act="rename"]') as HTMLElement).click()
    await settle()
    expect(made('people.rename')).toEqual([{ person: 1, name: 'Ana Maria Costa' }])
  })

  it('merges into the first selected, deletes, and names a handle', async () => {
    const authoring = start()
    pick('Banco Atl'); pick('Banco Atlântico')
    ;(document.querySelector('[data-act="merge"]') as HTMLElement).click()
    await settle()
    expect(made('people.merge')).toEqual([{ source: 3, target: 2 }])
    authoring.clear(); pick('Ana Costa')
    vi.stubGlobal('confirm', () => true)
    ;(document.querySelector('[data-act="delete"]') as HTMLElement).click()
    await settle()
    expect(made('people.delete')).toEqual([{ people: [1], handles: [] }])
    authoring.clear()
    window.location.hash = '#unrecognized'; window.dispatchEvent(new HashChangeEvent('hashchange'))
    pick('+351912000418')
    vi.stubGlobal('prompt', () => 'Rui Pereira')
    ;(document.querySelector('[data-act="name"]') as HTMLElement).click()
    await settle()
    expect(made('people.link')).toEqual([{ service: 'WhatsApp', identifier: '+351912000418', person: 'Rui Pereira' }])
  })

  it('a tile dropped on another merges it there', async () => {
    start()
    pick('Banco Atl')
    const event = new Event('drop', { bubbles: true, cancelable: true })
    Object.defineProperty(event, 'dataTransfer', { value: {
      types: ['application/x-caixa-identities'], getData: () => JSON.stringify([2]),
    } })
    tile('Banco Atlântico').dispatchEvent(event)
    await settle()
    expect(made('people.merge')).toEqual([{ source: 2, target: 3 }])
  })

  it("adds a subcategory, and the work bar's Update draws the changes", async () => {
    start()
    vi.stubGlobal('prompt', () => 'Cousins')
    ;(document.querySelector('.sub-add') as HTMLElement).click()
    await settle(); await settle()
    expect(made('people.subcategory.add')).toEqual([{ category: 'family', name: 'Cousins', parent: null }])
    expect((document.querySelector('.workbar') as HTMLElement).hidden).toBe(false)
    ;(document.querySelector('.workbar .update') as HTMLElement).click()
    await settle()
    expect(made('people.update')).toEqual([{}])
  })

  it('from disk: no tools, and nothing is selected', () => {
    ;(0, eval)(SCRIPT)
    document.body.innerHTML = page  // (the test page is http:, so the script's own start reveals)
    window.Caixa.served = () => false
    const view = window.Caixa.identities(document.querySelector('.identities'), rows)
    expect(window.Caixa.authoring(view, document.querySelector('.identities'))).toBeNull()
    expect((document.querySelector('.identities-authoring') as HTMLElement).hidden).toBe(true)
  })
})

describe('Caixa.mail (ticket 20261130-13)', () => {
  it('shows the conversations newest first, few at a time, and filters by label', () => {
    document.body.innerHTML = '<main class="shell-main"><div class="mail-account" data-pieces=\'[]\' data-labels=\'["Inbox","Sent"]\'>' +
      '<div class="mail-labels"><button data-label="" aria-pressed="true">All</button><button data-label="Sent">Sent</button></div>' +
      '<div class="mail-rows"></div></div></main>'
    ;(0, eval)(SCRIPT)
    const rows = Array.from({ length: 2000 }, (_, n) => ({
      d: `2024-01-${String(1 + (n % 28)).padStart(2, '0')}`, t: `Subject ${n}`, p: 'Ana Costa', n: 1 + (n % 3),
      l: n % 4 === 0 ? ['Sent'] : ['Inbox'], h: `../../People/A/Mail/x/${n}.html`,
    }))
    const view = window.Caixa.mail(document.querySelector('.mail-account'), rows)
    expect(view.shown().length).toBe(2000)
    expect(document.querySelectorAll('.mail-row').length).toBeLessThanOrEqual(500)
    expect(document.querySelector('.mail-row a')!.getAttribute('href')).toBe('../../People/A/Mail/x/0.html')
    ;(document.querySelector('[data-label="Sent"]') as HTMLElement).click()
    expect(view.shown().length).toBe(500)
    expect(view.shown().every((r: any) => r.l.includes('Sent'))).toBe(true)
  })
})

describe('the documents list from its data (ticket 20261130-14)', () => {
  it('draws every document from the pieces and filters them by a word', async () => {
    const INDEX = readFileSync(join(repository, 'caixa', 'documents', 'templates', 'documents-index.js'), 'utf8')
    document.body.innerHTML = '<div class="controls" hidden><input class="doc-filter"><select class="year-from"><option value=""></option></select>' +
      '<select class="year-to"><option value=""></option></select></div>' +
      '<section class="entries"><ul class="first"><li class="entry-doc" data-words="x">First</li></ul>' +
      '<div class="entries-list" data-pieces=\'[".data/documents-1.js"]\' hidden></div></section>'
    const rows = Array.from({ length: 300 }, (_, n) => ({
      w: n === 7 ? 'water bill aguas do vale' : `statement ${n}`, y: '2024', i: '2024-01-01', d: '1 January 2024',
      t: n === 7 ? 'Water bill' : `Statement ${n}`, c: `2024/x/x.html#d-${n}`, m: '', g: [], h: `2024/x/${n}.pdf`,
    }))
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, text: async () => piece('documents', 1, 1, rows) })))
    ;(0, eval)(SCRIPT)
    window.Caixa.served = () => true
    ;(0, eval)(INDEX)
    await new Promise(resolve => setTimeout(resolve, 5))
    await new Promise(resolve => setTimeout(resolve, 0))
    expect((document.querySelector('ul.first') as HTMLElement).hidden).toBe(true)
    const holder = document.querySelector('.entries-list') as HTMLElement
    expect(holder.hidden).toBe(false)
    expect(holder.querySelectorAll('.entry-doc').length).toBeGreaterThan(10)
    const filter = document.querySelector('.doc-filter') as HTMLInputElement
    filter.value = 'Águas'
    filter.dispatchEvent(new Event('input'))
    expect(Array.from(holder.querySelectorAll('.entry-doc .title')).map(el => el.textContent)).toEqual(['Water bill'])
  })
})

describe('Caixa.identityPage (ticket 20261130-15)', () => {
  const years = [2019, 2020, 2021, 2022, 2023, 2024]
  const pieces: Record<string, string[]> = {}
  const texts: Record<string, string> = {}
  for (const y of years) {
    const entries = Array.from({ length: y === 2024 ? 1000 : 3 }, (_, n) => ({
      t: `${y}-03-${String(1 + (n % 28)).padStart(2, '0')}T10:${String(n % 60).padStart(2, '0')}:00+00:00`, source: 'iMessage',
      day: `${y}-03-${String(1 + (n % 28)).padStart(2, '0')}`, label: `March ${y}`, html: `<article class="entry">m ${y} ${n}</article>`,
    }))
    pieces[String(y)] = [`.data/entries-${y}-1.js`]
    texts[`.data/entries-${y}-1.js`] = piece(`entries-${y}`, 1, 1, entries)
  }
  pieces['2020'].push('.data/documents-2020-1.js')
  texts['.data/documents-2020-1.js'] = piece('documents-2020', 1, 1, [
    { t: '2020-05-01T00:00:00+00:00', source: 'PDF', day: '2020-05-01', label: '1 May 2020', html: '<article class="entry k-document">School trip</article>' },
  ])
  const manifest = {
    name: 'Ana Costa', kind: 'person', category: 'family',
    years: years.map(y => ({ year: y, count: y === 2024 ? 1000 : 3 })),
    sources: [{ name: 'iMessage', count: 1015 }, { name: 'PDF', count: 1 }], roles: {}, together: [],
    weeks: Object.fromEntries(years.map(y => [String(y), Array.from({ length: 54 }, (_, w) => (w === 9 ? 3 : 0))])), pieces,
  }
  let fetched: string[]

  const start = (hash: string) => {
    document.body.innerHTML = '<main class="shell-main"><div class="identity" data-identity=\'' + JSON.stringify(manifest) + '\'>' +
      years.map(y => `<button data-year="${y}">${y}</button>`).join('') +
      '<button data-source="iMessage">iMessage</button><button data-source="PDF">PDF</button>' +
      '<button data-all="years">All</button><button data-all="sources">All</button><button class="reset">Reset filters</button>' +
      '<p class="identity-chips"></p><div class="identity-calendar"></div><div class="identity-entries"></div><ol class="entries-static"></ol></div></main>'
    history.replaceState(null, '', hash || location.pathname)
    fetched = []
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url === '/api/caixa/rpc') return { ok: true, json: async () => ({ ok: true, result: {} }) }  // (box.status, as it starts)
      fetched.push(url)
      return { ok: true, text: async () => texts[url] }
    }))
    ;(0, eval)(SCRIPT)
    window.Caixa.served = () => true
    return window.Caixa.identityPage(document.querySelector('.identity'))
  }
  const settle = async () => { for (let n = 0; n < 4; n++) await new Promise(resolve => setTimeout(resolve, 0)) }
  const shownText = () => Array.from(document.querySelectorAll('.identity-entries .entry')).map(el => el.textContent)

  it('restores the address: those years only, that source only, merged by time', async () => {
    const page = start('#years=2019,2020&sources=PDF')
    await page.ready
    await settle()
    expect(fetched.sort()).toEqual(['.data/documents-2020-1.js', '.data/entries-2019-1.js', '.data/entries-2020-1.js'])
    expect(shownText()).toEqual(['School trip'])
    expect(document.querySelectorAll('.identity-calendar .cal-row').length).toBe(2)
    expect(location.hash).toBe('#years=2019,2020&sources=PDF')
    ;(document.querySelector('.reset') as HTMLElement).click()
    await settle()
    expect(location.hash).toBe('')
    expect(document.querySelectorAll('.identity-calendar .cal-row').length).toBe(6)
    expect(document.querySelectorAll('.identity-entries .entry').length).toBeLessThanOrEqual(500)
  })

  it('opens on the latest year, and a year toggled joins the choice and the address', async () => {
    const page = start('')
    await page.ready
    await settle()
    expect(fetched).toEqual(['.data/entries-2024-1.js'])
    expect(document.querySelectorAll('.identity-entries .entry').length).toBe(200)  // a page of them
    ;(document.querySelector('[data-year="2019"]') as HTMLElement).click()
    await settle()
    expect(location.hash).toBe('#years=2019,2024')
    expect(fetched).toContain('.data/entries-2019-1.js')
  })

  it("a week in the calendar shows its year and jumps to the week's first entry (ticket 20261130-20)", async () => {
    const page = start('')
    await page.ready
    await settle()
    await page.jump('2019', 8)  // 1–3 March 2019: week 8, Monday first, as Python's %W counts
    await settle()
    expect(page.state.years).toContain('2019')
    const jumped = document.querySelector('.identity-entries .jumped')
    expect(jumped?.textContent).toMatch(/^m 2019 /)
    expect(document.querySelectorAll('.identity-calendar .cal-week[role="button"]').length).toBeGreaterThan(0)
  })
})

describe('Caixa.identityTools (ticket 20261130-16)', () => {
  const page = '<main class="shell-main"><div class="identity" data-identity=\'{"id": 7, "name": "Ana Costa", "kind": "person", "category": ""}\'>' +
    '<div class="identity-tools" data-served hidden><button data-tool="rename">Rename</button><button data-tool="merge">Merge into…</button>' +
    '<button data-kind-to="organization">Organization</button><button data-category-to="friends">Friends</button>' +
    '<button data-tool="add-name">Add</button></div>' +
    '<div class="workbar" data-served hidden><span class="what"></span><button class="update">Update the pages</button></div></div></main>'
  let calls: any[]
  const start = () => {
    document.body.innerHTML = page
    calls = []
    vi.stubGlobal('fetch', vi.fn(async (_url: string, init: any) => {
      const call = JSON.parse(init.body)
      calls.push(call)
      const result = call.method === 'pages.pending' ? { changes: 1 }
        : call.method === 'people.list' ? { people: [{ id: 7, name: 'Ana Costa' }, { id: 9, name: 'Ana Maria Costa' }] } : {}
      return { ok: true, json: async () => ({ ok: true, result }) }
    }))
    ;(0, eval)(SCRIPT)
    window.Caixa.served = () => true
    return window.Caixa.identityTools(document.querySelector('.identity'))
  }
  const settle = async () => { for (let n = 0; n < 4; n++) await new Promise(resolve => setTimeout(resolve, 0)) }
  const made = (method: string) => calls.filter(c => c.method === method).map(c => c.params)
  const click = (selector: string) => (document.querySelector(selector) as HTMLElement).click()

  it('renames, sets the kind and the category, merges into one found by name, and adds a handle', async () => {
    start()
    vi.stubGlobal('prompt', () => 'Ana C.')
    click('[data-tool="rename"]'); await settle()
    click('[data-kind-to="organization"]'); await settle()
    click('[data-category-to="friends"]'); await settle()
    vi.stubGlobal('prompt', () => 'ana maria costa')
    click('[data-tool="merge"]'); await settle()
    vi.stubGlobal('prompt', () => '+351 912 000 418')
    click('[data-tool="add-name"]'); await settle()
    expect(made('people.rename')).toEqual([{ person: 7, name: 'Ana C.' }])
    expect(made('people.kind')).toEqual([{ people: [7], kind: 'organization' }])
    expect(made('people.categorize')).toEqual([{ people: [7], category: 'friends', subcategory: null }])
    expect(made('people.merge')).toEqual([{ source: 7, target: 9 }])
    expect(made('people.link')).toEqual([{ service: '', identifier: '+351 912 000 418', person: 7 }])
    expect((document.querySelector('.workbar') as HTMLElement).hidden).toBe(false)
    click('.workbar .update'); await settle()
    expect(made('people.update')).toEqual([{}])
  })

  it('from disk: nothing', () => {
    ;(0, eval)(SCRIPT)
    document.body.innerHTML = page
    window.Caixa.served = () => false
    expect(window.Caixa.identityTools(document.querySelector('.identity'))).toBeNull()
  })
})

describe('Caixa.namesToMatch (ticket 20261130-17)', () => {
  const page = '<main class="shell-main"><div class="names-to-match"><nav class="names-tabs">' +
    '<button class="pill" data-source="" aria-pressed="true">All</button>' +
    '<button class="pill" data-source="author" aria-pressed="false">PDF authors</button>' +
    '<button class="pill" data-source="filename_tag" aria-pressed="false">Tags in file names</button></nav>' +
    '<p class="names-note" data-static>Matching them needs Caixa running.</p><ol class="names-drawn"><li>Notário Silva</li></ol>' +
    '<div class="names-served" data-served hidden><p class="names-count"></p><ol class="names-rows"></ol></div>' +
    '<div class="workbar" data-served hidden><span class="what"></span><button class="update">Update the pages</button></div></div></main>'
  const names = [
    { id: 1, name: 'Banco Atlântico SA', source: 'author', status: 'pending', items: 3, person_id: null, person: null,
      best: { person_id: 4, name: 'Banco Atlântico', kind: 'business', reason: 'the same name without “SA”' } },
    { id: 2, name: 'Notário Silva', source: 'author', status: 'pending', items: 2, person_id: null, person: null, best: null },
    { id: 3, name: 'Viagem', source: 'filename_tag', status: 'pending', items: 1, person_id: null, person: null, best: null },
  ]
  let calls: any[]
  const decided = (found: number, status: string, person: string | null) =>
    ({ name: { ...names.find(n => n.id === found)!, status, person, person_id: person ? 5 : null, ...(status === 'pending' ? {} : { best: null }) }, moved: 0, pending: { changes: 1 } })
  const start = () => {
    document.body.innerHTML = page
    calls = []
    vi.stubGlobal('fetch', vi.fn(async (_url: string, init: any) => {
      const call = JSON.parse(init.body)
      calls.push(call)
      const p = call.params
      const result = call.method === 'identities.names' ? { names: names.filter(n => !p.source || n.source === p.source) }
        : call.method === 'pages.pending' ? { changes: 1 }
        : call.method === 'people.list' ? { people: [{ id: 4, name: 'Banco Atlântico' }, { id: 6, name: 'Rui Silva' }] }
        : call.method === 'identities.match' ? decided(p.found, 'matched', p.person === 4 ? 'Banco Atlântico' : 'Rui Silva')
        : call.method === 'identities.new' ? decided(p.found, 'matched', names.find(n => n.id === p.found)!.name)
        : call.method === 'identities.tag' ? decided(p.found, 'tag', null)
        : call.method === 'identities.undo' ? decided(p.found, 'pending', null) : {}
      return { ok: true, json: async () => ({ ok: true, result }) }
    }))
    ;(0, eval)(SCRIPT)
    window.Caixa.served = () => true
    return window.Caixa.namesToMatch(document.querySelector('.names-to-match'))
  }
  const settle = async () => { for (let n = 0; n < 6; n++) await new Promise(resolve => setTimeout(resolve, 0)) }
  const made = (method: string) => calls.filter(c => c.method === method).map(c => c.params)
  const row = (found: number) => document.querySelector(`.names-rows [data-found="${found}"]`) as HTMLElement
  const click = (within: HTMLElement, selector: string) => (within.querySelector(selector) as HTMLElement).click()

  it('lists the names from Caixa, each with its best match and why', async () => {
    await start().ready
    expect(made('identities.names')).toEqual([{}])
    expect((document.querySelector('.names-drawn') as HTMLElement).hidden).toBe(true)
    expect(document.querySelectorAll('.names-rows [data-found]').length).toBe(3)
    expect(row(1).textContent).toContain('Banco Atlântico')
    expect(row(1).textContent).toContain('the same name without “SA”')
    expect(row(1).textContent).toContain('PDF author')
    expect(row(2).querySelector('[data-do="match"]')).toBeNull() // no best match to offer
    expect(document.querySelector('.names-count')?.textContent).toContain('3 names')
  })

  it('matches, matches another, makes a new identity of a kind, keeps a tag, and undoes', async () => {
    await start().ready
    click(row(1), '[data-do="match"]'); await settle()
    expect(made('identities.match')).toEqual([{ found: 1, person: 4 }])
    expect(row(1).textContent).toContain('Matched to Banco Atlântico')
    click(row(1), '[data-do="undo"]'); await settle()
    expect(made('identities.undo')).toEqual([{ found: 1 }])
    expect(row(1).querySelector('[data-do="match"]')).not.toBeNull()
    vi.stubGlobal('prompt', () => 'rui silva')
    click(row(2), '[data-do="another"]'); await settle()
    expect(made('identities.match')[1]).toEqual({ found: 2, person: 6 })
    ;(row(3).querySelector('select.kind') as HTMLSelectElement).value = 'organization'
    click(row(3), '[data-do="new"]'); await settle()
    expect(made('identities.new')).toEqual([{ found: 3, kind: 'organization' }])
    click(row(3), '[data-do="undo"]'); await settle()
    click(row(3), '[data-do="tag"]'); await settle()
    expect(made('identities.tag')).toEqual([{ found: 3 }])
    expect(row(3).textContent).toContain('Kept as a tag')
    expect((document.querySelector('.workbar') as HTMLElement).hidden).toBe(false)
  })

  it('a tab asks for that source only', async () => {
    const view = start()
    await view.ready
    ;(document.querySelector('[data-source="filename_tag"]') as HTMLElement).click(); await settle()
    expect(made('identities.names')[1]).toEqual({ source: 'filename_tag' })
    expect(document.querySelectorAll('.names-rows [data-found]').length).toBe(1)
    expect(document.querySelector('[data-source="filename_tag"]')?.getAttribute('aria-pressed')).toBe('true')
  })

  it('from disk: no matching, and the tabs filter the names drawn', async () => {
    ;(0, eval)(SCRIPT)
    document.body.innerHTML = page.replace('<li>Notário Silva</li>', '<li data-source="author">Notário Silva</li><li data-source="filename_tag">Viagem</li>')
    window.Caixa.served = () => false
    expect(window.Caixa.namesToMatch(document.querySelector('.names-to-match'))).toBeNull()
    await window.Caixa.ready()
    ;(document.querySelector('[data-source="filename_tag"]') as HTMLElement).click()
    const shown = Array.from(document.querySelectorAll('.names-drawn li')).filter(li => !(li as HTMLElement).hidden).map(li => li.textContent)
    expect(shown).toEqual(['Viagem'])
  })
})

describe('Caixa.find (ticket 20261130-18)', () => {
  const page = '<nav class="shell-nav"><form class="shell-find" role="search" data-home="../index.html" hidden>' +
    '<input type="search" class="find-input"><div class="find-results" hidden></div></form></nav><main class="shell-main"></main>'
  const ana = { n: 'Ana Costa', k: 'identity', h: 'People/Ana%20Costa/Ana%20Costa.html', s: 'Person', a: ['Aninhas'] }
  const texts: Record<string, string> = {
    '../.data/find-1.js': piece('find', 1, 1, [{ l: 'a', p: ['.data/find-a-1.js'] }, { l: 'c', p: ['.data/find-c-1.js'] }, { l: 's', p: ['.data/find-s-1.js'] }]),
    '../.data/find-a-1.js': piece('find-a', 1, 1, [ana]),
    '../.data/find-c-1.js': piece('find-c', 1, 1, [ana, { n: 'Costa Family', k: 'group', h: 'Groups/Costa%20Family/Costa%20Family.html', s: '120 items', a: [] }]),
    '../.data/find-s-1.js': piece('find-s', 1, 1, [{ n: 'School trip', k: 'document', h: 'Documents/PDF/2024/x.pdf', s: '2024', a: ['Travel'] }]),
  }
  const settle = async () => { for (let n = 0; n < 6; n++) await new Promise(resolve => setTimeout(resolve, 0)) }
  const groups = () => Array.from(document.querySelectorAll('.find-group')).map(g =>
    [g.querySelector('h3')!.textContent, Array.from(g.querySelectorAll('a')).map(a => [a.textContent, a.getAttribute('href')])])
  const type = async (find: any, text: string) => {
    ;(document.querySelector('.find-input') as HTMLInputElement).value = text
    await find.run()
  }

  it('from disk: shows the box, loads only the letter typed, and groups by section', async () => {
    document.body.innerHTML = page
    window.Caixa.served = () => false
    const injected: string[] = []
    window.Caixa.inject = (src: string) => {
      injected.push(src)
      setTimeout(() => (0, eval)(texts[src]), 0)
    }
    const find = window.Caixa.find(document.querySelector('.shell-find'))
    expect((document.querySelector('.shell-find') as HTMLElement).hidden).toBe(false)
    await type(find, 'cost')
    expect(injected).toEqual(['../.data/find-1.js', '../.data/find-c-1.js'])
    expect(groups()).toEqual([
      ['Identities', [['Ana Costa', '../People/Ana%20Costa/Ana%20Costa.html']]],
      ['Group Texts', [['Costa Family', '../Groups/Costa%20Family/Costa%20Family.html']]],
    ])
    await type(find, 'aninh')  // another name
    expect(groups()).toEqual([['Identities', [['Ana Costa', '../People/Ana%20Costa/Ana%20Costa.html']]]])
    await type(find, 'ana fam')  // every word must begin a word
    expect(groups()).toEqual([])
    await type(find, '')
    expect((document.querySelector('.find-results') as HTMLElement).hidden).toBe(true)
  })

  it('served: adds what is inside the documents, and the latest answer wins', async () => {
    document.body.innerHTML = page
    let slow: (() => void) | null = null
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: any) => {
      if (url === '/api/caixa/rpc') {
        const query = JSON.parse(init.body).params.query
        const hits = [{ item_id: 'pdf:1', title: query === 'school' ? 'School trip' : 'Old answer', page: 2,
                        snippet: 'a [school] visit', file_path: 'Documents/PDF/2024/x y.pdf' }]
        if (query === 'sch') await new Promise<void>(resolve => { slow = resolve })
        return { ok: true, json: async () => ({ ok: true, result: { hits } }) }
      }
      return { ok: true, text: async () => texts[url] }
    }))
    window.Caixa.served = () => true
    const find = window.Caixa.find(document.querySelector('.shell-find'))
    ;(document.querySelector('.find-input') as HTMLInputElement).value = 'sch'
    const first = find.run()
    await settle()
    await type(find, 'school')
    slow!(); await first
    const shown = groups()
    expect(shown.map(g => g[0])).toEqual(['Documents', 'Inside documents'])
    expect(shown[1][1]).toEqual([['School trip, page 2', '../Documents/PDF/2024/x%20y.pdf#page=2']])
    expect(document.querySelector('.find-group mark')?.textContent).toBe('school')
  })
})

describe('While Caixa works, and a box open read-only (ticket 20261130-20)', () => {
  const page = '<main class="shell-main"><a class="pill" href="#" data-served hidden>Match</a>' +
    '<div class="workbar" data-served hidden><span class="what"></span><button class="update">Update the pages</button></div></main>'
  let calls: any[]
  let jobs: any[]
  let readOnly: boolean
  const start = () => {
    document.body.className = ''
    document.body.innerHTML = page
    calls = []
    vi.stubGlobal('fetch', vi.fn(async (_url: string, init: any) => {
      const call = JSON.parse(init.body)
      calls.push(call)
      const result = call.method === 'jobs.list' ? jobs
        : call.method === 'box.status' ? { read_only: readOnly }
        : call.method === 'pages.pending' ? { changes: 0 } : {}
      return { ok: true, json: async () => ({ ok: true, result }) }
    }))
    window.Caixa?.__watching?.stop()
    delete (window as any).Caixa  // a page starts with a Caixa of its own
    ;(0, eval)(SCRIPT)
    window.Caixa.served = () => true
  }
  const settle = async () => { for (let n = 0; n < 6; n++) await new Promise(resolve => setTimeout(resolve, 0)) }
  const made = (method: string) => calls.filter(c => c.method === method)

  it('says what Caixa is doing, holds changes until it is done, then shows what it drew', async () => {
    readOnly = false
    jobs = [{ id: 3, kind: 'refresh', status: 'running', message: 'Writing the pages' }]
    start()
    let reloaded = 0
    window.Caixa.afterWork = () => { reloaded++ }
    await window.Caixa.ready()
    await settle()
    const bar = document.querySelector('.workbar') as HTMLElement
    expect(bar.hidden).toBe(false)
    expect(bar.textContent).toContain('Caixa is working: Writing the pages')
    expect((bar.querySelector('.update') as HTMLButtonElement).disabled).toBe(true)
    await window.Caixa.change('people.rename', { person: 1, name: 'Ana C.' })
    expect(made('people.rename')).toEqual([])  // held
    expect(document.querySelector('.shell-problem')?.textContent).toContain('still working')
    jobs = []
    await window.Caixa.__watching.look()
    expect(bar.hidden).toBe(true)
    expect(reloaded).toBe(1)
    await window.Caixa.change('people.rename', { person: 1, name: 'Ana C.' })
    expect(made('people.rename').length).toBe(1)
    window.Caixa.__watching.stop()
  })

  it('read-only: no tool shows, and no change is sent', async () => {
    readOnly = true
    jobs = []
    start()
    await window.Caixa.ready()

    await settle()
    expect(document.body.classList.contains('caixa-read-only')).toBe(true)
    expect((document.querySelector('[data-served]') as HTMLElement).hidden).toBe(true)
    expect(window.Caixa.__watching).toBeFalsy()
    await window.Caixa.change('people.rename', { person: 1, name: 'Ana C.' })
    expect(made('people.rename')).toEqual([])
  })
})
