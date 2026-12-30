import { useState } from 'react'
import type { Job, NoteVault } from '../api.ts'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import css from '../caixa.module.css'

const ACTIVE = new Set(['queued', 'running'])
const brings = (job: Job, vault: NoteVault): boolean => job.kind === 'import' && job.collector === 'obsidian' && job.source === vault.source

/** The vaults of notes in the box: each with what the box has of it, a way to bring it up to date from where it came, and one to
 * draw the reader again. Both are jobs, followed on the Jobs page. Settings shows this only when the box has any and can be changed. */
export function ObsidianSection({ vaults }: { vaults: readonly NoteVault[] }) {
  const { jobs } = useCaixa()
  const store = useStore()
  const t = useT()
  const [started, setStarted] = useState(false)
  const [failure, setFailure] = useState<string | undefined>()
  const running = jobs.filter(job => ACTIVE.has(job.status))
  const drawing = running.some(job => job.kind === 'obsidian-draw')
  const start = async (method: string, given: Record<string, string>) => {
    setStarted(false); setFailure(undefined)
    const reply = await store.api.call(method, given)
    if (!reply.ok) { setFailure(reply.error.message); return }
    setStarted(true)
    await store.refreshJobs()
  }
  return (
    <div className={css.card} role="region" aria-label={t('obsidian.heading')}>
      <h3>{t('obsidian.heading')}</h3>
      <p className={css.muted}>{t('obsidian.lead')}</p>
      {vaults.map((vault) => {
        const busy = running.some(job => brings(job, vault))
        return (
          <div key={vault.name} role="group" aria-label={vault.name}>
            <h4>{vault.name}</h4>
            <p>{t(vault.commit ? vault.branch ? 'obsidian.what.branch' : 'obsidian.what.commit' : 'obsidian.what', {
              holds: vault.holds, when: new Date(vault.updated).toLocaleString(), commit: vault.commit ?? '', branch: vault.branch ?? '',
            })}</p>
            <p className={css.muted}>{t(vault.there ? 'obsidian.from' : 'obsidian.from.gone', { path: vault.source })}</p>
            <div className={css.actions}>
              <button type="button" className={css.button} disabled={busy} aria-label={`${t('obsidian.update')} ${vault.name}`} aria-describedby="caixa-obsidian-update" onClick={() => void start('obsidian.update', { vault: vault.name })}>{t('obsidian.update')}</button>
            </div>
            {busy && <p className={css.muted}>{t('obsidian.busy')}</p>}
          </div>
        )
      })}
      <div className={css.actions}>
        <button type="button" className={css.button} disabled={drawing} aria-describedby="caixa-obsidian-draw" onClick={() => void start('obsidian.draw', {})}>{t('obsidian.draw')}</button>
      </div>
      {started && running.length === 0 && <p role="status">{t('photos.started')}</p>}
      {failure && <p className={css.error} role="alert">{t('common.error', { message: failure })}</p>}
      <p id="caixa-obsidian-update" className={css.help}><strong>{t('obsidian.update')}:</strong> {t('obsidian.update.help')}</p>
      <p id="caixa-obsidian-draw" className={css.help}><strong>{t('obsidian.draw')}:</strong> {t('obsidian.draw.help')}</p>
    </div>
  )
}
