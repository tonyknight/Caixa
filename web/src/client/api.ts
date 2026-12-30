/** The browser's side of `/api/caixa/*`: plain `fetch` to the owner-only routes (same origin, with Caixa's session cookie). */

export interface CaixaError {
  readonly code: number
  readonly message: string
  readonly kind: string
  readonly data?: unknown
}

export type CaixaResult<T> = { readonly ok: true; readonly result: T } | { readonly ok: false; readonly error: CaixaError }

export type WorkerState = 'running' | 'restarting' | 'failed' | 'stopped'

const unreachable = (message: string): CaixaResult<never> => ({
  ok: false,
  error: { code: -32001, message, kind: 'worker_unavailable' },
})

/** Call a worker method; a network failure is reported as `worker_unavailable`, never thrown. */
export async function call<T = unknown>(
  method: string,
  params: Record<string, unknown> = {},
  fetcher: typeof fetch = fetch,
): Promise<CaixaResult<T>> {
  try {
    const response = await fetcher('/api/caixa/rpc', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ method, params }),
      credentials: 'same-origin',
    })
    return (await response.json()) as CaixaResult<T>
  } catch {
    return unreachable('Caixa could not be reached.')
  }
}

/** Whether Caixa's service is running. */
export async function workerState(fetcher: typeof fetch = fetch): Promise<WorkerState> {
  try {
    const response = await fetcher('/api/caixa/status', { credentials: 'same-origin' })
    const body = (await response.json()) as { worker?: WorkerState }
    return body.worker ?? 'stopped'
  } catch {
    return 'stopped'
  }
}

/** Follow the worker's notifications; returns the function that stops following. */
export function follow(
  onEvent: (name: string, payload: unknown) => void,
  make: (url: string) => EventSource = url => new EventSource(url),
): () => void {
  const source = make('/api/caixa/events')
  const names = ['job.progress', 'job.finished', 'preview.progress', 'inbox.changed', 'worker.state']
  for (const name of names) {
    source.addEventListener(name, (event) => {
      let payload: unknown
      try { payload = JSON.parse((event as MessageEvent<string>).data) } catch { return }
      onEvent(name, payload)
    })
  }
  return () => source.close()
}

// --- What the worker returns (see caixa/service.py) -------------------------------------------

export interface ImportRecord {
  readonly id: number
  readonly collector: string
  readonly status: string
  readonly started_at: string
  readonly inserted: number
  readonly updated: number
  readonly unchanged: number
}

/** A vault of the box: its name, its type in words, what is in it ("312 artists, 540 albums and 6,104 songs") and how much
 * room it takes ("41.2 GB"). */
export interface BoxVault {
  readonly name: string
  readonly type: string | null
  readonly count: number | null
  readonly holds: string | null
  readonly size?: string | null
  readonly missing?: number
  /** Whether the vault's own settings let the sources (MusicBrainz and others) be asked about it; null where nobody ever is. */
  readonly looks_up?: boolean | null
}

/** A vault of notes (see `caixa.obsidian.importing.held`). */
export interface NoteVault {
  readonly name: string
  readonly kind: 'folder' | 'repository'
  readonly notes: number
  readonly holds: string
  /** When it was last brought up to date. */
  readonly updated: string
  readonly source: string
  /** Whether the folder it came from is there. */
  readonly there: boolean
  /** Of a repository: the branch and the commit that the box has. */
  readonly branch: string | null
  readonly commit: string | null
}

export interface BoxStatus {
  readonly name: string
  readonly root: string
  readonly items: number
  readonly by_type: Readonly<Record<string, number>>
  readonly people: number
  readonly owner: string | null
  readonly imports: readonly ImportRecord[]
  /** Null for a box without photos; `count` is null when they cannot be counted (a broken database). */
  readonly photos?: { readonly count: number | null; readonly videos?: number; readonly moving?: boolean } | null
  /** Each null for a box without any. A vault that cannot be read (a broken database) has no `count`. */
  readonly audio?: { readonly vaults: readonly BoxVault[] } | null
  readonly video?: { readonly vaults: readonly BoxVault[] } | null
  readonly obsidian?: { readonly vaults: readonly NoteVault[] } | null
}

/** What would happen when the videos leave the photo library (see `caixa.photos.videos.look`). */
export interface VideosToMove {
  readonly videos: number
  readonly size: string
  readonly clips: number
  readonly albums: readonly { readonly name: string; readonly videos: number; readonly photos: number }[]
  readonly vaults: readonly { readonly name: string; readonly there: number }[]
  /** Where they go, which is `new` when the box has no home videos yet. */
  readonly vault: string
  readonly new: boolean
  /** It was stopped, after so many had `moved`. */
  readonly begun: boolean
  readonly moved: number
}

/** One property of a collector's options JSON Schema (the subset the worker validates). */
export interface OptionSpec {
  readonly type?: 'string' | 'integer' | 'number' | 'boolean'
  readonly default?: string | number | boolean
  readonly enum?: readonly (string | number)[]
  readonly minimum?: number
  readonly maximum?: number
  readonly title?: string
  readonly description?: string
  /** The option is a file on this computer: the form offers to browse for it. */
  readonly 'x-picker'?: 'file'
  /** The option is for other tools (kept for them): the form does not show it. */
  readonly 'x-hidden'?: boolean
  /** Words for each choice of an `enum` (the value is shown when a choice has none). */
  readonly 'x-labels'?: Readonly<Record<string, string>>
  /** Choices that cannot be picked now, and why. */
  readonly 'x-unavailable'?: Readonly<Record<string, string>>
  /** What a text option may well be, by the answer to another option: filled in until something else is typed. */
  readonly 'x-suggested'?: { readonly option: string; readonly names: Readonly<Record<string, string>> }
  /** Asked only when another option has one of these values. */
  readonly 'x-when'?: { readonly option: string; readonly is: readonly string[] }
}

export interface OptionsSchema {
  readonly type: 'object'
  readonly properties: Readonly<Record<string, OptionSpec>>
  readonly required?: readonly string[]
}

/** What a source is, in sentences, and what is asked about it. */
export interface AskedResult {
  readonly about: readonly string[]
  readonly options_schema: OptionsSchema
}

export interface CollectorDescription {
  readonly id: string
  readonly name: string
  readonly platform: string
  readonly inputs: readonly string[]
  readonly how_to_export: string
  readonly options_schema: OptionsSchema
  readonly source: string
  /** It looks at a source first, and has questions of its own about each (`ask`). */
  readonly asks?: boolean
}

export interface PreviewResult {
  readonly items: number
  readonly conversations: number
  readonly first: string | null
  readonly last: string | null
  readonly participants: readonly string[]
  readonly unresolved: readonly string[]
  readonly warnings: readonly string[]
  /** What was found, in sentences, shown instead of the counts. */
  readonly about?: readonly string[]
  /** Why it cannot be imported as it is. */
  readonly blocked?: string
}

/** How far a preview or an import is. */
export interface Step {
  readonly stage: string
  readonly current: number
  readonly total: number | null
  readonly message: string
}

export interface ImportResult {
  readonly inserted: number
  readonly updated: number
  readonly unchanged: number
  readonly pages: number
  /** Messages this import gave a translation (absent in results saved by older versions). */
  readonly translated?: number
  readonly unresolved: readonly string[]
  readonly warnings: readonly string[]
  /** True once this import has been undone. */
  readonly undone?: boolean
  /** The PDF import's session log, relative to the box: what was decided about each document. */
  readonly session_log?: string
}

/** What reading an mbox into the mail index found (the result of a `mail-read` job). */
export interface MailReadResult {
  readonly mails: number
  readonly sources: readonly { readonly path: string; readonly member: string; readonly account: string; readonly mails: number; readonly reused: boolean }[]
}

/** The import that can be undone now (the newest), or why none can. */
export interface UndoInfo {
  readonly job: number | null
  readonly collector?: string
  readonly source?: string
  readonly taken?: string
  readonly people_changes?: number
  /** What someone did since that goes too, in sentences. */
  readonly since?: readonly string[]
  readonly reason: string | null
  /** The last import, when it can never be undone; `reason` says why. */
  readonly blocked?: number
}

export type JobStatus = 'queued' | 'running' | 'done' | 'failed' | 'cancelled' | 'interrupted'

export interface Job {
  readonly id: number
  readonly kind: string
  readonly collector: string | null
  readonly source: string | null
  readonly options: Readonly<Record<string, unknown>>
  readonly status: JobStatus
  readonly stage: string | null
  readonly current: number
  readonly total: number | null
  readonly message: string | null
  readonly result: ImportResult | null
  readonly error: string | null
  readonly log: string | null
  readonly created_at: string
  readonly started_at: string | null
  readonly finished_at: string | null
}

export interface FileEntry {
  readonly name: string
  readonly path: string
  readonly kind: 'file' | 'directory'
  readonly size: number | null
  readonly modified: string
  readonly absolute?: string
}

export interface FilesListing {
  readonly path: string
  readonly parent: string | null
  readonly roots: readonly string[]
  readonly entries: readonly FileEntry[]
}

export interface InboxListing {
  readonly path: string
  readonly entries: readonly FileEntry[]
}

export interface JobLog {
  readonly text: string
  readonly size: number
  readonly truncated: boolean
}

export interface Person {
  readonly id: number
  readonly name: string
  readonly is_owner: boolean
  readonly aliases: number
  readonly items: number
}

/** A number, address or name that no person is known for yet. */
export interface Handle {
  readonly service: string
  readonly identifier: string
  readonly display_name: string | null
  readonly messages: number
  readonly collector: string
}

/** What removing people returns: how many went, and the job that deletes their data and redraws. */
/** Changes to people saved but not yet drawn on the pages (Caixa's window: they wait for Update). */
export interface Pending {
  readonly changes: number
  readonly scope: 'index' | 'pages' | null
}

export interface Removal {
  readonly removed: number
  readonly remembered: number
  readonly job: Job | null
  readonly pending?: Pending
}

/** What a change to people returns: the person as they now are, and the job that redraws pages. */
export interface PersonChange {
  readonly person: Person
  readonly job: Job | null
  readonly pending?: Pending
}

export interface WorkerInfo {
  readonly version: string
  readonly protocol: number
  readonly read_only: boolean
  readonly methods: readonly string[]
  /** The commit of the code the worker runs ('' when unknown; absent from older workers). */
  readonly commit?: string
  /** When the worker started (ISO). */
  readonly started?: string
  /** True when Caixa's code on disk is newer than the running worker: it must be restarted. */
  readonly restart_needed?: boolean
}

export interface BrowseListing {
  readonly path: string
  readonly entries: readonly FileEntry[]
}

export interface SettingsReply {
  readonly values: Readonly<Record<string, string | number | boolean>>
  readonly schema: OptionsSchema
  readonly box: { readonly root: string; readonly name: string }
  /** Whether a translation key is saved for the endpoint (the key itself never reaches the page). */
  readonly translation?: { readonly key_saved: boolean }
  /** Whether Apple Intelligence (the Mac's own model) can be used now, and why not. */
  readonly apple?: { readonly ready: boolean; readonly message: string }
}

/** How many people one source of contacts can name, or why it cannot. */
export interface ContactsSource { readonly on: boolean; readonly people: number; readonly problem: string }
export interface ContactsCheck { readonly mac: ContactsSource; readonly file: ContactsSource }

/** What resetting a box did. */
export interface ResetResult {
  readonly removed: number
  /** Files above .caixa/ that Caixa did not write, left in place. */
  readonly left: readonly string[]
  readonly names_kept: number
}

/** What taking every PDF out of a box did. */
export interface ClearDocumentsResult {
  readonly documents: number
  readonly files: number
  readonly tags: number
  readonly identities: number
  /** Files under Documents/ that Caixa did not write, left in place. */
  readonly left: readonly string[]
}

/** What trying the translation endpoint with one sample sentence came to. */
export type TranslationTest =
  | { readonly ok: true; readonly sample: string; readonly translation: string; readonly seconds: number; readonly local: boolean; readonly used_key: boolean }
  | { readonly ok: false; readonly message: string }

/** What trying the summaries endpoint on a made-up conversation came to. */
export type SummariesTest =
  | { readonly ok: true; readonly summary: string; readonly words: number; readonly seconds: number; readonly local: boolean; readonly used_key: boolean }
  | { readonly ok: false; readonly message: string }

/** A box opened lately (from Caixa's own memory, not from the box). */
export interface RecentBox {
  readonly path: string
  readonly name: string
  readonly opened: string | null
  /** False when the folder is no longer there. */
  readonly exists: boolean
}

/** The unfinished import: which source, how far through the steps, what was typed and chosen. */
export interface ImportDraft {
  readonly collector: string
  readonly step: string
  readonly source: string
  readonly values: Readonly<Record<string, string | boolean>>
}

/** What is remembered between runs: boxes, and where you were in the open one. */
export interface SessionInfo {
  readonly recent: readonly RecentBox[]
  readonly last_box: string | null
  readonly box: string | null
  readonly view: string | null
  readonly draft: ImportDraft | null
}

/** Where `caixa serve` serves a file of the box: at its own address, so the pages' links work. */
export const boxUrl = (path: string): string => `/box/${path.split('/').map(encodeURIComponent).join('/')}`

/** The worker, as the pages use it. Every method resolves to a result; none throws. */
export interface Api {
  boxStatus(): Promise<CaixaResult<BoxStatus>>
  boxCreate(path: string, name: string, owner: string): Promise<CaixaResult<BoxStatus>>
  boxOpen(path: string): Promise<CaixaResult<BoxStatus>>
  collectors(): Promise<CaixaResult<CollectorDescription[]>>
  /** What a source is, and what is asked about it (for a collector that `asks`). */
  ask(collector: string, source: string): Promise<CaixaResult<AskedResult>>
  /** With a `token`, the preview's progress is announced (`preview.progress`) and it can be cancelled. */
  preview(collector: string, source: string, options: Record<string, unknown>, token?: string): Promise<CaixaResult<PreviewResult>>
  cancelPreview(token: string): Promise<CaixaResult<{ cancelled: boolean }>>
  undoInfo(): Promise<CaixaResult<UndoInfo>>
  /** Undo the newest import (runs as a job). */
  undo(): Promise<CaixaResult<Job>>
  /** Run an earlier import again, with the same source and options. */
  again(job: number): Promise<CaixaResult<Job>>
  startImport(collector: string, source: string, options: Record<string, unknown>): Promise<CaixaResult<Job>>
  cancel(job: number): Promise<CaixaResult<Job>>
  jobs(limit?: number): Promise<CaixaResult<Job[]>>
  jobLog(job: number): Promise<CaixaResult<JobLog>>
  files(path?: string, showHidden?: boolean): Promise<CaixaResult<FilesListing>>
  inbox(): Promise<CaixaResult<InboxListing>>
  browse(path?: string): Promise<CaixaResult<BrowseListing>>
  settings(): Promise<CaixaResult<SettingsReply>>
  saveSettings(values: Record<string, unknown>): Promise<CaixaResult<SettingsReply>>
  /** Take everything imported out of the box, keeping its settings (and, unless asked, the names given). */
  resetBox(forgetNames: boolean): Promise<CaixaResult<ResetResult>>
  clearDocuments(): Promise<CaixaResult<ClearDocumentsResult>>
  /** How many people the saved contacts settings can name (this Mac's Contacts, the vCard file). */
  checkContacts(): Promise<CaixaResult<ContactsCheck>>
  /** Save the translation key for this endpoint's host (an empty key forgets it). */
  saveTranslationKey(endpoint: string, key: string): Promise<CaixaResult<{ key_saved: boolean }>>
  /** Try the endpoint, model and key (the saved key when none is given) with one sample sentence. */
  testTranslation(values: Record<string, unknown>, key: string): Promise<CaixaResult<TranslationTest>>
  info(): Promise<CaixaResult<WorkerInfo>>
  session(): Promise<CaixaResult<SessionInfo>>
  /** Keep the section (`view`) and/or the import `draft` (null clears it) for the open box. */
  setSession(values: { view?: string | null; draft?: ImportDraft | null }): Promise<CaixaResult<SessionInfo>>
  forgetBox(path: string): Promise<CaixaResult<SessionInfo>>
  /** A text report to paste when something does not work; with a source, it checks that source. */
  diagnostics(collector?: string, source?: string): Promise<CaixaResult<{ text: string }>>
  people(): Promise<CaixaResult<{ people: Person[] }>>
  unresolved(): Promise<CaixaResult<{ handles: Handle[] }>>
  link(service: string, identifier: string, person: number | string, move?: boolean): Promise<CaixaResult<PersonChange>>
  rename(person: number, name: string): Promise<CaixaResult<PersonChange>>
  merge(source: number, target: number): Promise<CaixaResult<PersonChange>>
  /** Take people (by id or name) and unnamed handles out of the box, with their conversations. */
  remove(people: (number | string)[], handles: { service: string; identifier: string }[]): Promise<CaixaResult<Removal>>
  /** Any worker method, for the pages that need one the wrappers above do not cover. */
  call<T = unknown>(method: string, params?: Record<string, unknown>): Promise<CaixaResult<T>>
  /** Follow the worker's notifications; returns the function that stops following. */
  follow(onEvent: (name: string, payload: unknown) => void): () => void
}

export function makeApi(fetcher: typeof fetch = fetch, makeSource?: (url: string) => EventSource): Api {
  const run = <T,>(method: string, params: Record<string, unknown> = {}) => call<T>(method, params, fetcher)
  return {
    boxStatus: () => run('box.status'),
    boxCreate: (path, name, owner) => run('box.create', { path, name, owner }),
    boxOpen: path => run('box.open', { path }),
    collectors: () => run('collectors.list'),
    ask: (collector, source) => run('import.ask', { collector, source }),
    preview: (collector, source, options, token) => run('import.preview', token ? { collector, source, options, token } : { collector, source, options }),
    cancelPreview: token => run('import.preview.cancel', { token }),
    undoInfo: () => run('import.undo.info'),
    undo: () => run('import.undo'),
    again: job => run('import.again', { job }),
    startImport: (collector, source, options) => run('import.start', { collector, source, options }),
    cancel: job => run('import.cancel', { job }),
    jobs: (limit = 100) => run('jobs.list', { limit }),
    jobLog: job => run('jobs.log', { job }),
    files: (path, showHidden = false) => run('files.list', path === undefined ? { show_hidden: showHidden } : { path, show_hidden: showHidden }),
    inbox: () => run('inbox.list'),
    browse: path => run('browse.list', path === undefined ? {} : { path }),
    settings: () => run('settings.get'),
    saveSettings: values => run('settings.set', { values }),
    checkContacts: () => run('contacts.check'),
    resetBox: forgetNames => run('box.reset', { forget_names: forgetNames }),
    clearDocuments: () => run('documents.clear', {}),
    saveTranslationKey: (endpoint, key) => run('translation.key', { endpoint, key }),
    testTranslation: (values, key) => run('translation.test', { values, key }),
    info: () => run('worker.info'),
    session: () => run('session.get'),
    setSession: values => run('session.set', { values }),
    forgetBox: path => run('session.forget', { path }),
    diagnostics: (collector, source) => run('diagnostics.report', collector && source ? { collector, source } : {}),
    people: () => run('people.list'),
    unresolved: () => run('people.unresolved'),
    link: (service, identifier, person, move = false) => run('people.link', { service, identifier, person, move }),
    rename: (person, name) => run('people.rename', { person, name }),
    merge: (source, target) => run('people.merge', { source, target }),
    remove: (people, handles) => run('people.delete', { people, handles }),
    call: run,
    follow: onEvent => follow(onEvent, makeSource),
  }
}
