// Shared by the end-to-end tests: the real `caixa serve` (Caixa's own window, served by Python, in a
// throwaway Caixa home) and a browser when one is installed.
import { execFileSync, spawn, type ChildProcess } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

export const web = fileURLToPath(new URL('..', import.meta.url))
export const repository = join(web, '..')
export const caixaOk = (() => { try { execFileSync('caixa', ['--version'], { stdio: 'ignore' }); return true } catch { return false } })()
export const canRun = caixaOk

/** The Playwright browser library, or undefined when none is installed. */
export function playwright(): { chromium: { launch: () => Promise<any> } } | undefined {
  try { return createRequire(import.meta.url)('playwright') } catch { return undefined }
}

export interface Running {
  readonly base: string
  readonly link: string
  readonly cookie: string
  readonly work: string
  readonly stop: () => Promise<void>
  readonly rpc: (method: string, params?: Record<string, unknown>) => Promise<{ ok: boolean; result?: any; error?: any }>
}

/** Start `caixa serve` (no browser of its own) in a fresh Caixa home, and open its address (it needs no signing in). */
export async function startCaixa(options: { caixaHome?: string; args?: string[]; work?: string } = {}): Promise<Running> {
  const home = mkdtempSync(join(tmpdir(), 'caixa-home-'))
  const work = options.work ?? mkdtempSync(join(tmpdir(), 'caixa-work-'))  // (a work folder given is the caller's to remove)
  // CAIXA_HOME: what Caixa remembers between runs (the last box) must not leak between tests, or into a real home
  const env = { ...process.env, CAIXA_HOME: options.caixaHome ?? join(home, 'caixa-home'), PYTHONUNBUFFERED: '1' }
  const server: ChildProcess = spawn('caixa', ['serve', '--no-browser', '--port', '0', ...(options.args ?? [])], { env, cwd: work, stdio: ['ignore', 'pipe', 'inherit'] })
  const link = await new Promise<string>((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('caixa serve did not print its address')), 60_000)
    let seen = ''
    server.stdout!.on('data', (chunk: Buffer) => {
      seen += chunk.toString()
      const found = /http:\/\/127\.0\.0\.1:\d+\//.exec(seen)
      if (found) { clearTimeout(timer); resolve(found[0]) }
    })
    server.on('exit', code => { clearTimeout(timer); reject(new Error(`caixa serve stopped (exit ${code})`)) })
  })
  const base = new URL(link).origin
  const cookie = ''  // (no sign-in: any browser on this computer is answered)
  return {
    base, link, cookie, work,
    rpc: async (method, params = {}) => await (await fetch(`${base}/api/caixa/rpc`, {
      method: 'POST', headers: { cookie, 'content-type': 'application/json' }, body: JSON.stringify({ method, params }),
    })).json() as { ok: boolean; result?: any; error?: any },
    stop: async () => {
      const ended = new Promise(resolve => server.once('exit', resolve))
      server.kill('SIGTERM')
      await Promise.race([ended, new Promise(resolve => setTimeout(resolve, 10_000))])
      if (server.exitCode === null && server.signalCode === null) { server.kill('SIGKILL'); await ended }  // (one that will not stop must not hold the box)
      rmSync(home, { recursive: true, force: true })
      if (!options.work) rmSync(work, { recursive: true, force: true })
    },
  }
}

/** Open Caixa's window in a browser. */
export async function openCaixa(browser: any, running: Running, viewport = { width: 1280, height: 1000 }): Promise<any> {
  const page = await browser.newPage({ viewport })
  await page.goto(running.link, { waitUntil: 'networkidle' })
  await page.locator('[data-testid="caixa-page"]').waitFor({ timeout: 15_000 })
  return page
}

/** The synthetic fixture family (the same one the Python tests use), built into a new folder. */
export function buildFixtures(into: string): Record<string, string> {
  const code = [
    'import json, sys',
    "sys.path.insert(0, 'tools/chattr/tests')",
    'from pathlib import Path',
    'from fixtures import build_all, family',
    'paths = {k: str(v) for k, v in build_all(Path(sys.argv[1])).paths.items()}',
    "paths['ana_phone'] = family.ANA.phones[0]  # a number the family's daughter texts from",
    'print(json.dumps(paths))',
  ].join('\n')
  return JSON.parse(execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' }).trim().split('\n').pop()!)
}

/** The made-up photos (`tools/qfoto/tests/photo_family.py`), built into a folder; returns it. */
export function buildPhotos(into: string): string {
  const code = [
    'import sys',
    "sys.path.insert(0, 'tools/qfoto/tests')",
    'from pathlib import Path',
    'from photo_family import build',
    'build(Path(sys.argv[1]))',
  ].join('\n')
  execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' })
  return into
}

/** Two qaudio vaults of made-up sounds (`tools/qaudio/tests/audio_family.py`), `Songs` and `Old Time Radio`, in a new
 * folder. Nobody is asked about the people in them, who do not exist. */
export function buildAudio(into: string): string {
  const code = [
    'import sys',
    "sys.path.insert(0, 'tools/qaudio/tests')",
    'from pathlib import Path',
    'from audio_family import build',
    'from qaudio import commands',
    "made, vaults = build(Path(sys.argv[1]) / 'from'), Path(sys.argv[1]) / 'vaults'",
    "commands.take_in(vaults / 'Songs', made.music, purpose='music', look_up=False)",
    "commands.take_in(vaults / 'Old Time Radio', made.radio, purpose='spoken', look_up=False)",
  ].join('\n')
  execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' })
  return join(into, 'vaults')
}

/** Two qvideo vaults of made-up videos (`tools/qvideo/tests/video_family.py`), `Music Videos` and `Home Videos`, in a new
 * folder. Nobody is asked about the people in them, who do not exist. */
export function buildVideo(into: string): string {
  const code = [
    'import sys',
    "sys.path.insert(0, 'tools/qvideo/tests')",
    'from pathlib import Path',
    'from video_family import build',
    'from qvideo import commands',
    "made, vaults = build(Path(sys.argv[1]) / 'from'), Path(sys.argv[1]) / 'vaults'",
    "commands.take_in(vaults / 'Music Videos', made.music, purpose='entertainment', look_up=False)",
    "commands.take_in(vaults / 'Home Videos', made.home, purpose='home')",
  ].join('\n')
  execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' })
  return join(into, 'vaults')
}

/** A folder as a phone fills it, with photos and videos of the same people in it (`tests/fixtures/photos_and_videos.py`). */
export function buildMixed(into: string): string {
  const code = [
    'import sys',
    "sys.path[:0] = ['tests/fixtures', 'tools/qfoto/tests']",
    'from pathlib import Path',
    'from photos_and_videos import build',
    'build(Path(sys.argv[1]))',
  ].join('\n')
  execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' })
  return into
}

/** A photo library in `into` from before there was a place for videos, with four among its photos
 * (`tests/fixtures/photos_and_videos.py`). */
export function buildOlderLibrary(into: string): string {
  const code = [
    'import sys',
    "sys.path[:0] = ['tests/fixtures', 'tools/qfoto/tests']",
    'from pathlib import Path',
    'from photos_and_videos import build, library',
    "library(Path(sys.argv[1]) / 'Photos', build(Path(sys.argv[1]) / 'from'))",
  ].join('\n')
  execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' })
  return join(into, 'Photos')
}

/** Save a picture of the page when `CAIXA_SHOTS` names a folder (for looking at a change by eye). */
export async function shot(page: any, name: string): Promise<void> {
  const folder = process.env.CAIXA_SHOTS
  if (folder) await page.screenshot({ path: join(folder, `${name}.png`) })
}

/** The synthetic PDF family (`tests/fixtures/pdf_family.py`), built into a new folder; returns it. */
export function buildPdfFamily(into: string): string {
  const code = [
    'import sys',
    "sys.path.insert(0, 'tests/fixtures')",
    'from pathlib import Path',
    'from pdf_family import build_pdf_family',
    'print(build_pdf_family(Path(sys.argv[1])).root)',
  ].join('\n')
  return execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' }).trim().split('\n').pop()!
}

/** A box of the PDF family, read by the stand-in model (`tests/fixtures/stand_in_documents.py`)
 *  and filed by year and author, built into a new folder; returns the box's folder. */
export function buildDocumentsBox(into: string): string {
  const code = [
    'import sys',
    "sys.path[:0] = ['tests/fixtures', 'tools/chattr/tests']",
    'from pathlib import Path',
    'from pdf_family import build_pdf_family',
    'from stand_in_documents import DocumentModel',
    'from stub_server import StubServer',
    'from caixa import settings',
    'from caixa.box import Box',
    'from caixa.collectors.pdfImport import PdfCollector',
    'base = Path(sys.argv[1])',
    "family = build_pdf_family(base / 'pdfs')",
    "(base / 'pdfs' / 'answers.json').unlink()",
    'server = StubServer()',
    'server.respond = DocumentModel(family).respond',
    "box = Box.create(base / 'Box', name='Documents box')",
    "settings.save(box, {'documents.ocr': False, 'summaries.provider': 'endpoint', 'summaries.endpoint': server.endpoint, 'summaries.model': 'stand-in-documents'})",
    "PdfCollector().run(box, base / 'pdfs', {'workers': 1}, lambda step: None)",
    'server.close()',
    'print(box.root)',
  ].join('\n')
  return execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' }).trim().split('\n').pop()!
}

/** Wait for a started job to end (done), or throw. */
export async function jobDone(running: Running, started: { ok: boolean; result?: any }, wait = 120_000): Promise<any> {
  if (!started.ok) throw new Error(`could not start: ${JSON.stringify(started)}`)
  const end = Date.now() + wait
  while (Date.now() < end) {
    const job = (await running.rpc('jobs.get', { job: started.result.id })).result
    if (['done', 'failed', 'cancelled'].includes(job.status)) {
      if (job.status !== 'done') throw new Error(`the job ${job.status}: ${job.error}`)
      return job
    }
    await new Promise(resolve => setTimeout(resolve, 200))
  }
  throw new Error('the job did not finish')
}

/** A box with everything the pages show: the PDF family (read by the stand-in model), a WhatsApp
 *  chat and its group, and mail; opened in `running`. Returns the box's folder. */
export async function buildFullBox(running: Running): Promise<string> {
  const fixtures = buildFixtures(mkdtempSync(join(tmpdir(), 'caixa-fixtures-')))
  const box = buildDocumentsBox(running.work)
  const opened = await running.rpc('box.open', { path: box })
  if (!opened.ok) throw new Error(JSON.stringify(opened))
  await jobDone(running, await running.rpc('import.start', { collector: 'whatsapp', source: join(fixtures.whatsapp!, 'WhatsApp Chat - Ana Costa', '_chat.txt') }))
  await jobDone(running, await running.rpc('import.start', { collector: 'imessage', source: fixtures.imessage! }))  // (it holds a group chat)
  const read = await jobDone(running, await running.rpc('mail.read', { source: fixtures.mbox!, account: 'Gmail' }))
  const source = read.result.sources[0].source_id
  await running.rpc('mail.choose', { source, addresses: ['joao.costa@example.org', 'ana.costa@example.com'] })
  await jobDone(running, await running.rpc('mail.import', { source }))
  return box
}
