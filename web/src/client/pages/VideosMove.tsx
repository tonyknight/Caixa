import { useState } from 'react'
import type { VideosToMove } from '../api.ts'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import css from '../caixa.module.css'

const ACTIVE = new Set(['queued', 'running'])

/** The videos among the photos of a box from before there was a place for them (see `caixa.photos.videos`): first what would
 * happen is said, then they move to the home videos. `moving`: it was stopped, and goes on. */
export function VideosMove({ videos, moving }: { videos: number; moving: boolean }) {
  const { jobs } = useCaixa()
  const store = useStore()
  const t = useT()
  const [look, setLook] = useState<VideosToMove | undefined>()
  const [vault, setVault] = useState('')
  const [looking, setLooking] = useState(false)
  const [started, setStarted] = useState(false)
  const [failure, setFailure] = useState<string | undefined>()
  const busy = jobs.some(job => ACTIVE.has(job.status) && job.kind === 'photos-videos')
  if (!videos && !moving && !busy) return null

  const ask = async () => {
    setLooking(true); setFailure(undefined); setStarted(false)
    const reply = await store.api.call<VideosToMove>('photos.videos', {})
    setLooking(false)
    if (!reply.ok) { setFailure(reply.error.message); return }
    setLook(reply.result); setVault(reply.result.vault)
  }
  const move = async () => {
    setFailure(undefined)
    const reply = await store.api.call('photos.videos.move', { vault: look?.new ? '' : vault })
    if (!reply.ok) { setFailure(reply.error.message); return }
    setLook(undefined); setStarted(true)
    await store.refreshJobs()
  }
  const there = look?.vaults.find(one => one.name === vault)?.there ?? 0
  return (
    <div role="group" aria-label={t('photos.videos')}>
      <h4>{t('photos.videos')}</h4>
      <p className={css.help}>{t(moving && !busy ? 'photos.videos.stopped' : 'photos.videos.help')}</p>
      {look && !busy && (
        <div>
          {look.videos > 0 && <p><strong>{t(look.new ? 'photos.videos.new' : 'photos.videos.into', { count: look.videos.toLocaleString(), size: look.size, vault })}</strong></p>}
          {look.moved > 0 && <p>{t('photos.videos.moved', { count: look.moved.toLocaleString() })}</p>}
          {look.vaults.length > 1 && !look.begun && (
            <label className={css.field}>
              <span>{t('photos.videos.where')}</span>
              <select className={css.select} value={vault} onChange={event => setVault(event.target.value)}>
                {look.vaults.map(one => <option key={one.name} value={one.name}>{one.name}</option>)}
              </select>
            </label>
          )}
          <ul>
            {there > 0 && <li>{t('photos.videos.there', { count: there.toLocaleString() })}</li>}
            <li>{t('photos.videos.known')}</li>
            {look.albums.length > 0 && <li>{t('photos.videos.albums', { names: look.albums.map(one => `${one.name} (${one.videos.toLocaleString()})`).join(', ') })}</li>}
            {look.clips > 0 && <li>{t('photos.videos.clips', { count: look.clips.toLocaleString() })}</li>}
          </ul>
          <p className={css.banner}>{t('photos.videos.final')}</p>
        </div>
      )}
      <div className={css.actions}>
        {look && !busy ? (
          <>
            <button type="button" className={`${css.button} ${css.primary}`} onClick={() => void move()}>{t(look.begun ? 'photos.videos.goOn' : 'photos.videos.yes')}</button>
            <button type="button" className={css.button} onClick={() => setLook(undefined)}>{t('photos.videos.no')}</button>
          </>
        ) : <button type="button" className={css.button} disabled={busy || looking} onClick={() => void ask()}>{t('photos.videos.look')}</button>}
      </div>
      {busy && <p className={css.muted}>{t('photos.busy')}</p>}
      {started && !busy && <p role="status">{t('photos.started')}</p>}
      {failure && <p className={css.error} role="alert">{t('common.error', { message: failure })}</p>}
    </div>
  )
}
