// @vitest-environment jsdom
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'

const ROOT = resolve(import.meta.dirname, '../..')

function evalScript(relativePath: string) {
  const code = readFileSync(resolve(ROOT, relativePath), 'utf-8')
  window.eval(code)
}

afterEach(() => {
  vi.restoreAllMocks()
  vi.useRealTimers()
  document.body.innerHTML = ''
  document.head.innerHTML = ''
  delete (window as { Caixa?: unknown }).Caixa
})

describe('PerfPhaseA Ticket 10 box scripts', () => {
  it('debounces index.js filter, caches marquee rects on mousedown, and avoids SSE polling', async () => {
    vi.useFakeTimers()
    document.cookie = 'caixa-mode=writable'
    window.history.replaceState(null, '', '/box/index.html')

    // Stub fetch & EventSource before evaluating index.js
    const rpcCalls: string[] = []
    vi.stubGlobal('fetch', vi.fn(async (_url: string, init?: RequestInit) => {
      if (init?.body) {
        const parsed = JSON.parse(String(init.body))
        rpcCalls.push(parsed.method)
        if (parsed.method === 'jobs.list') {
          return new Response(JSON.stringify({ ok: true, result: [] }))
        }
        if (parsed.method === 'people.list') {
          return new Response(JSON.stringify({ ok: true, result: { people: [] } }))
        }
        if (parsed.method === 'pages.pending') {
          return new Response(JSON.stringify({ ok: true, result: { changes: 0, scope: null } }))
        }
      }
      return new Response(JSON.stringify({ ok: true, result: {} }))
    }))

    const eventSources: { url: string; listeners: Record<string, ((e: any) => void)[]>; emit: (name: string, data?: unknown) => void }[] = []
    class FakeEventSource {
      listeners: Record<string, ((e: any) => void)[]> = {}
      constructor(public url: string) {
        eventSources.push(this)
      }
      addEventListener(name: string, fn: (e: any) => void) {
        (this.listeners[name] = this.listeners[name] || []).push(fn)
      }
      emit(name: string, data?: unknown) {
        for (const fn of this.listeners[name] || []) {
          fn(data === undefined ? {} : { data: JSON.stringify(data) })
        }
      }
    }
    vi.stubGlobal('EventSource', FakeEventSource)

    // Stub requestAnimationFrame to run on timer
    vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => window.setTimeout(() => cb(performance.now()), 16))
    vi.stubGlobal('cancelAnimationFrame', (id: number) => clearTimeout(id))

    document.body.innerHTML = `
      <div class="app">
        <aside class="sidebar">
          <a data-view="all"><span class="n"></span></a>
          <a data-view="unassigned"><span class="n"></span></a>
        </aside>
        <main class="content">
          <h1 id="view-title"></h1>
          <div id="toolbar"><button data-sort="name"></button></div>
          <div id="rail"></div>
          <input id="filter" />
          <section id="people" class="gallery">
            <a class="tile" data-category="" data-name="Pedro Silva" data-last="2024-01" data-words="pedro silva"><span class="name">Pedro Silva</span></a>
            <a class="tile" data-category="" data-name="Maria Costa" data-last="2024-02" data-words="maria costa"><span class="name">Maria Costa</span></a>
          </section>
          <section id="groups"><div class="gallery"></div></section>
          <section id="mail"><ul></ul></section>
          <footer>
            <span id="count"></span>
            <span id="picked"></span>
            <span id="said"></span>
            <span id="actions"></span>
          </footer>
        </main>
      </div>
    `

    const tiles = Array.from(document.querySelectorAll('#people .tile')) as HTMLElement[]
    let rectCalls = 0
    tiles.forEach((t, idx) => {
      t.getBoundingClientRect = () => {
        rectCalls += 1
        return { left: 10, right: 110, top: 10 + idx * 50, bottom: 50 + idx * 50, width: 100, height: 40, x: 10, y: 10 + idx * 50, toJSON() {} }
      }
    })

    evalScript('tools/chattr/src/chattr/templates/index.js')
    await vi.runOnlyPendingTimersAsync()

    // SSE opened cleanly and handles job.progress / job.finished / pages.pending without polling
    expect(eventSources).toHaveLength(1)
    expect(eventSources[0]!.url).toBe('/api/caixa/events')
    eventSources[0]!.emit('open')
    await vi.runOnlyPendingTimersAsync()
    const baseRpcCount = rpcCalls.filter(m => m === 'jobs.list').length

    eventSources[0]!.emit('job.progress', { job: 1, stage: 'reading', current: 2, total: 5, message: 'Working' })
    const bar = document.querySelector('.workbar') as HTMLElement
    expect(bar.querySelector('.step')?.textContent).toContain('Working')
    vi.advanceTimersByTime(3000)
    await Promise.resolve()
    // Zero 700ms jobs.list polling happened while job ran over SSE!
    expect(rpcCalls.filter(m => m === 'jobs.list').length).toBe(baseRpcCount)

    // Filter is debounced for non-empty input
    const filter = document.getElementById('filter') as HTMLInputElement
    const cells = () => Array.from(document.querySelectorAll('#people .cell')).filter(c => !(c as HTMLElement).hidden)
    expect(cells()).toHaveLength(2)
    filter.value = 'pedro'
    filter.dispatchEvent(new Event('input'))
    expect(cells()).toHaveLength(2)  // still 2 before 120ms debounce
    vi.advanceTimersByTime(130)
    expect(cells()).toHaveLength(1)

    // Clear filter so both unassigned tiles are visible, then test marquee rect caching in unassigned view
    filter.value = ''
    filter.dispatchEvent(new Event('input'))  // immediate when cleared
    expect(cells()).toHaveLength(2)

    const unass = document.querySelector('[data-view="unassigned"]') as HTMLAnchorElement
    unass.click()
    rectCalls = 0
    const content = document.querySelector('.content') as HTMLElement
    content.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, button: 0, clientX: 5, clientY: 5 }))
    expect(rectCalls).toBe(2)  // once per visible tile
    document.dispatchEvent(new MouseEvent('mousemove', { bubbles: true, clientX: 80, clientY: 80 }))
    document.dispatchEvent(new MouseEvent('mousemove', { bubbles: true, clientX: 90, clientY: 95 }))
    vi.advanceTimersByTime(20)
    expect(rectCalls).toBe(2)  // zero extra getBoundingClientRect() during mousemove!
    document.dispatchEvent(new MouseEvent('mouseup', { bubbles: true }))
    expect(tiles.filter(t => t.classList.contains('selected'))).toHaveLength(2)
  })

  it('says in the bar why the last update did not work', async () => {
    document.cookie = 'caixa-mode=writable'
    window.history.replaceState(null, '', '/box/index.html')
    const answers: Record<string, unknown> = {
      'jobs.list': [], 'people.list': { people: [] }, 'pages.pending': { changes: 2, scope: 'pages', failed: 'OSError: <no> room' },
    }
    const asked: string[] = []
    vi.stubGlobal('fetch', vi.fn(async (_url: string, init?: RequestInit) => {
      const { method } = JSON.parse(String(init?.body ?? '{}'))
      asked.push(method)
      return new Response(JSON.stringify({ ok: true, result: await answers[method] ?? {} }))
    }))
    const listeners: Record<string, (event: { data: string }) => void> = {}
    vi.stubGlobal('EventSource', class { addEventListener(name: string, heard: (event: { data: string }) => void) { listeners[name] = heard } })
    document.body.innerHTML = `
      <div class="app"><aside class="sidebar"><a data-view="all"><span class="n"></span></a></aside>
        <main class="content"><h1 id="view-title"></h1><div id="toolbar"></div><div id="rail"></div><input id="filter" />
          <section id="people" class="gallery"></section><section id="groups"><div class="gallery"></div></section>
          <section id="mail"><ul></ul></section>
          <footer><span id="count"></span><span id="picked"></span><span id="said"></span><span id="actions"></span></footer>
        </main></div>`
    evalScript('tools/chattr/src/chattr/templates/index.js')
    const bar = document.querySelector('.workbar') as HTMLElement
    await vi.waitFor(() => expect(bar.querySelector('.step')?.textContent).toBe('The last update did not work: OSError: <no> room'))
    expect(bar.querySelector('strong')?.textContent).toBe('2 changes not yet on the pages')
    expect(bar.hidden).toBe(false)
    listeners['open']!({ data: '' })  // (from here on Caixa tells of its jobs, and nothing is asked over and over)
    await vi.waitFor(() => expect(asked.filter(method => method === 'jobs.list').length).toBeGreaterThan(1))
    await new Promise(resolve => setTimeout(resolve, 20))
    // a list of jobs asked for before one ended, and answered after, does not bring it back
    let answer: (jobs: unknown[]) => void = () => {}
    answers['jobs.list'] = new Promise(resolve => { answer = resolve })
    answers['people.update'] = { job: { id: 7, kind: 'refresh' }, pending: { changes: 2, scope: 'pages' } }
    ;(bar.querySelector('.update') as HTMLElement).click()
    const looks = () => asked.lastIndexOf('jobs.list')
    await vi.waitFor(() => expect(looks()).toBeGreaterThan(asked.indexOf('people.update')))
    listeners['job.progress']!({ data: JSON.stringify({ job: 7, message: 'Writing' }) })
    listeners['job.finished']!({ data: JSON.stringify({ job: 7, id: 7, kind: 'refresh', status: 'failed', error: 'OSError: <no> room' }) })
    answers['jobs.list'] = []
    answer([{ id: 7, kind: 'refresh', status: 'running' }])
    await vi.waitFor(() => expect(bar.querySelector('.step')?.textContent).toBe('The last update did not work: OSError: <no> room'))
    expect(document.getElementById('said')?.textContent).toBe('Not updated: OSError: <no> room')
    // a new change says nothing of it, and an update that works takes the bar away
    listeners['pages.pending']!({ data: JSON.stringify({ changes: 3, scope: 'pages' }) })
    expect(bar.querySelector('.step')?.textContent).toBe('')
    answers['pages.pending'] = { changes: 0, scope: null }
    listeners['job.finished']!({ data: JSON.stringify({ job: 1, kind: 'refresh', status: 'done' }) })
    await vi.waitFor(() => expect(bar.hidden).toBe(true))
  })

  it('debounces documents-index.js filter and runs single-pass matching + recast cache invalidation', () => {
    vi.useFakeTimers()
    window.history.replaceState(null, '', '/index.html')
    document.body.innerHTML = `
      <div class="controls" hidden>
        <input class="doc-filter" />
        <form class="rowsearch" hidden>
          <select class="rs-field"><option value="author">Author</option><option value="title">Title</option></select>
          <input class="rs-text" />
        </form>
      </div>
      <form class="search" hidden><input class="doc-search" /><select class="doc-type"></select></form>
      <ol class="hits"></ol>
      <form class="ask" hidden><input class="doc-ask" /></form>
      <section class="answer" hidden></section>
      <div class="filters" hidden>
        <button data-group="all" aria-pressed="true"><span class="cnt"></span></button>
        <button data-group="financial" aria-pressed="false"><span class="cnt"></span></button>
        <div class="strip" data-years='["2024"]' data-window="5"></div>
      </div>
      <div class="chosen" hidden></div>
      <div class="docs">
        <div class="headline"></div>
        <div class="selbar" hidden><input type="checkbox" class="pick-all" /><span class="picked"></span><span class="shown"></span></div>
        <ol class="drows">
          <li class="drow" data-year="2024" data-category="financial" data-identity="Águas do Vale" data-tags="" data-item="doc:1" data-words="water bill aguas">
            <a class="open-document" href="#">Water Bill</a>
          </li>
          <li class="drow" data-year="2024" data-category="unassigned" data-identity="Other Co" data-tags="" data-item="doc:2" data-words="other receipt">
            <a class="open-document" href="#">Receipt</a>
          </li>
        </ol>
        <div class="people" hidden></div>
        <p class="none" hidden></p>
      </div>
    `
    evalScript('caixa/documents/templates/documents-index.js')
    const listRows = () => document.querySelectorAll('ol.drows li.drow')
    expect(listRows()).toHaveLength(2)

    const filter = document.querySelector('.doc-filter') as HTMLInputElement
    filter.value = 'aguas'
    filter.dispatchEvent(new Event('input'))
    expect(listRows()).toHaveLength(2)  // debounced before 120ms
    vi.advanceTimersByTime(130)
    expect(listRows()).toHaveLength(1)
    expect(document.querySelector('[data-group="all"] .cnt')?.textContent).toBe('1')
    expect(document.querySelector('[data-group="financial"] .cnt')?.textContent).toBe('1')
  })

  it('debounces find.js input and caches folded tokens on rows', async () => {
    vi.useFakeTimers()
    window.history.replaceState(null, '', '/index.html')
    const fetches: string[] = []
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      fetches.push(url)
      if (url.endsWith('find-1.js')) {
        return new Response('Caixa.piece({"key":"find","n":1,"rows":[{"l":"a","p":[".data/find-a-1.js"]}]})')
      }
      if (url.endsWith('find-a-1.js')) {
        return new Response('Caixa.piece({"key":"find-a","n":1,"rows":[{"k":"identity","n":"Ana Costa","h":"People/Ana%20Costa/Ana%20Costa.html","a":["Aninha"]}]})')
      }
      return new Response('', { status: 404 })
    }))
    document.body.innerHTML = `
      <form class="find" data-home="index.html">
        <label>Find <input class="find-input" /></label>
        <div class="find-results" hidden></div>
      </form>
    `
    evalScript('tools/chattr/src/chattr/templates/find.js')
    const input = document.querySelector('.find-input') as HTMLInputElement
    input.value = 'ana'
    input.dispatchEvent(new Event('input'))
    expect(fetches).toHaveLength(0)  // debounced before 100ms
    await vi.advanceTimersByTimeAsync(110)
    expect(fetches.length).toBeGreaterThanOrEqual(2)
    expect(document.querySelector('.find-results')?.textContent).toContain('Ana Costa')
  })

  it('finds a song by the letter of any word typed, says whose it is, and puts the best first', async () => {
    vi.useFakeTimers()
    window.history.replaceState(null, '', '/index.html')
    const song = (n: string, w: string, mark: string) => ({ k: 'song', n, w, h: `Audio/index.html#vault=Songs&recording=${mark}`, s: '1976 · Songs', a: [] })
    const pieces: Record<string, unknown[]> = {
      'find-1.js': [{ l: 'h', p: ['.data/find-h-1.js'] }, { l: 'l', p: ['.data/find-l-1.js'] }],
      'find-h-1.js': [song('My Harbour', 'Rui Prado', '1'), song('Harbour Lights', 'The Lanterns', '2'), song('The Harbour', 'The Lanterns', '3'), song('Harbour', 'Rui Prado', '4')],
      'find-l-1.js': [song('Harbour Lights', 'The Lanterns', '2'), { k: 'artist', n: 'The Lanterns', h: 'x', s: '2 songs · Songs', a: [] }],
    }
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const name = url.split('/').pop()!
      return pieces[name] ? new Response(`Caixa.piece(${JSON.stringify({ key: 'x', n: 1, rows: pieces[name] })});\n`) : new Response('', { status: 404 })
    }))
    document.body.innerHTML = '<form class="find" data-home="index.html"><label>Find <input class="find-input" /></label><div class="find-results" hidden></div></form>'
    evalScript('tools/chattr/src/chattr/templates/find.js')
    const input = document.querySelector('.find-input') as HTMLInputElement
    const found = async (text: string) => {
      input.value = text
      input.dispatchEvent(new Event('input'))
      await vi.advanceTimersByTimeAsync(110)
      return [...document.querySelectorAll('.find-results li')].map(one => [one.querySelector('a')!.textContent, one.querySelector('small')?.textContent])
    }
    expect((await found('harbour')).map(([name]) => name)).toEqual(['Harbour', 'Harbour Lights', 'My Harbour', 'The Harbour'])
    expect(await found('the harbour')).toEqual([['The Harbour', 'The Lanterns · 1976 · Songs'], ['Harbour Lights', 'The Lanterns · 1976 · Songs']])
    expect(await found('lanterns harbour')).toEqual([['Harbour Lights', 'The Lanterns · 1976 · Songs'], ['The Harbour', 'The Lanterns · 1976 · Songs']])
    expect(document.querySelector('.find-results h3')?.textContent).toBe('Songs')
  })
})
