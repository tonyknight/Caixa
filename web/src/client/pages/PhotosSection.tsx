import { useState } from 'react'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import type { BoxStatus } from '../api.ts'
import type { CaixaKey } from '../locales.ts'
import css from '../caixa.module.css'
import { VideosMove } from './VideosMove.tsx'

const TASKS: readonly { readonly task: string; readonly name: CaixaKey; readonly help: CaixaKey }[] = [
  { task: 'scan', name: 'photos.scan', help: 'photos.scan.help' },
  { task: 'rebuild', name: 'photos.rebuild', help: 'photos.rebuild.help' },
  { task: 'maps', name: 'photos.maps', help: 'photos.maps.help' },
]
/** A library that has given its videos away has photos only. */
export const countKey = (held: NonNullable<BoxStatus['photos']>): CaixaKey => held.videos === 0 ? 'photos.countOnly' : 'photos.count'
const ACTIVE = new Set(['queued', 'running'])

/** Looking after the photos of the box (see `caixa.photos.upkeep`): three jobs, each started here and followed on the
 * Jobs page, and a fourth for the videos that are among them from before. Settings shows it only when the box has photos and can be changed. */
export function PhotosSection({ held }: { held: NonNullable<BoxStatus['photos']> }) {
  const { jobs } = useCaixa()
  const store = useStore()
  const t = useT()
  const [started, setStarted] = useState(false)
  const [failure, setFailure] = useState<string | undefined>()
  const running = new Set(jobs.filter(job => ACTIVE.has(job.status)).map(job => job.kind))
  const start = async (task: string) => {
    setStarted(false); setFailure(undefined)
    const reply = await store.api.call(`photos.${task}`, {})
    if (!reply.ok) { setFailure(reply.error.message); return }
    setStarted(true)
    await store.refreshJobs()
  }
  return (
    <div className={css.card} role="region" aria-label={t('photos.heading')}>
      <h3>{t('photos.heading')}</h3>
      <p>{held.count === null ? t('photos.countUnknown') : t(countKey(held), { count: held.count.toLocaleString() })}</p>
      <p className={css.muted}>{t('photos.lead')}</p>
      {TASKS.map(({ task, name, help }) => {
        const busy = running.has(`photos-${task}`)
        return (
          <div key={task}>
            <button type="button" className={css.button} disabled={busy} aria-describedby={`caixa-photos-${task}`} onClick={() => void start(task)}>{t(name)}</button>
            <p id={`caixa-photos-${task}`} className={css.help}>{t(busy ? 'photos.busy' : help)}</p>
          </div>
        )
      })}
      <VideosMove videos={held.videos ?? 0} moving={held.moving ?? false} />
      {started && running.size === 0 && <p role="status">{t('photos.started')}</p>}
      {failure && <p className={css.error} role="alert">{t('common.error', { message: failure })}</p>}
    </div>
  )
}
