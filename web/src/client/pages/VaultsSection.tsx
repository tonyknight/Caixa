import { useState } from 'react'
import type { BoxVault } from '../api.ts'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import type { CaixaKey } from '../locales.ts'
import css from '../caixa.module.css'

type Kind = 'audio' | 'video'
const TASKS = ['scan', 'rebuild', 'lookup'] as const
const ACTIVE = new Set(['queued', 'running'])
const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1)

/** The vaults of audio or of video in the box and looking after them (see `caixa.vaults.upkeep`): jobs of one vault each,
 * started here and followed on the Jobs page. Settings shows it only when the box has any and can be changed. */
export function VaultsSection({ kind, vaults }: { kind: Kind; vaults: readonly BoxVault[] }) {
  const { jobs } = useCaixa()
  const store = useStore()
  const t = useT()
  const [started, setStarted] = useState(false)
  const [failure, setFailure] = useState<string | undefined>()
  const name = (task: string): string => t(`${kind}.${task}` as CaixaKey)
  const running = new Set(jobs.filter(job => ACTIVE.has(job.status)).map(job => `${job.kind} ${String(job.options['vault'])}`))
  const start = async (task: string, vault: string) => {
    setStarted(false); setFailure(undefined)
    const reply = await store.api.call(`${kind}.${task}`, { vault })
    if (!reply.ok) { setFailure(reply.error.message); return }
    setStarted(true)
    await store.refreshJobs()
  }
  return (
    <div className={css.card} role="region" aria-label={t(`${kind}.heading`)}>
      <h3>{t(`${kind}.heading`)}</h3>
      <p className={css.muted}>{t(`${kind}.lead`)}</p>
      {vaults.map((vault) => {
        const busy = TASKS.filter(task => running.has(`${kind}-${task} ${vault.name}`))
        const readable = vault.holds !== null
        return (
          <div key={vault.name} role="group" aria-label={vault.name}>
            <h4>{vault.name}</h4>
            <p>{readable ? t(vault.size ? 'vault.what.size' : 'vault.what', { type: capital(vault.type ?? ''), holds: vault.holds, size: vault.size ?? '' }) : t('vault.unreadable')}</p>
            {!!vault.missing && <p className={css.muted}>{t('vault.missing', { count: vault.missing.toLocaleString() })}</p>}
            <div className={css.actions}>
              {TASKS.filter(task => task !== 'lookup' || vault.looks_up !== null).map(task => (
                <button key={task} type="button" className={css.button} disabled={busy.includes(task) || (task === 'lookup' && vault.looks_up === false && readable)} aria-label={`${name(task)} ${vault.name}`} aria-describedby={`caixa-${kind}-${task}`} onClick={() => void start(task, vault.name)}>{name(task)}</button>
              ))}
            </div>
            {busy.length > 0 && <p className={css.muted}>{t(busy.every(task => task === 'lookup') ? `${kind}.lookup.busy` : 'vault.busy')}</p>}
            {vault.looks_up === false && readable && <p className={css.muted}>{t('vault.lookup.off')}</p>}
          </div>
        )
      })}
      {started && running.size === 0 && <p role="status">{t('photos.started')}</p>}
      {failure && <p className={css.error} role="alert">{t('common.error', { message: failure })}</p>}
      {TASKS.map(task => <p key={task} id={`caixa-${kind}-${task}`} className={css.help}><strong>{name(task)}:</strong> {t(`${kind}.${task}.help`)}</p>)}
    </div>
  )
}
