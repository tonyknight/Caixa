import { useState } from 'react'
import type { AudioVault } from '../api.ts'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import type { CaixaKey } from '../locales.ts'
import css from '../caixa.module.css'

const TASKS: readonly { readonly task: string; readonly name: CaixaKey; readonly help: CaixaKey }[] = [
  { task: 'scan', name: 'audio.scan', help: 'audio.scan.help' },
  { task: 'rebuild', name: 'audio.rebuild', help: 'audio.rebuild.help' },
  { task: 'lookup', name: 'audio.lookup', help: 'audio.lookup.help' },
]
const ACTIVE = new Set(['queued', 'running'])
const capital = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1)

/** The vaults of audio in the box and looking after them (see `caixa.audio.upkeep`): jobs of one vault each, started here
 * and followed on the Jobs page. Settings shows it only when the box has audio and can be changed. */
export function AudioSection({ vaults }: { vaults: readonly AudioVault[] }) {
  const { jobs } = useCaixa()
  const store = useStore()
  const t = useT()
  const [started, setStarted] = useState(false)
  const [failure, setFailure] = useState<string | undefined>()
  const running = new Set(jobs.filter(job => ACTIVE.has(job.status)).map(job => `${job.kind} ${String(job.options['vault'])}`))
  const start = async (task: string, vault: string) => {
    setStarted(false); setFailure(undefined)
    const reply = await store.api.call(`audio.${task}`, { vault })
    if (!reply.ok) { setFailure(reply.error.message); return }
    setStarted(true)
    await store.refreshJobs()
  }
  return (
    <div className={css.card} role="region" aria-label={t('audio.heading')}>
      <h3>{t('audio.heading')}</h3>
      <p className={css.muted}>{t('audio.lead')}</p>
      {vaults.map((vault) => {
        const busy = TASKS.filter(({ task }) => running.has(`audio-${task} ${vault.name}`))
        return (
          <div key={vault.name} role="group" aria-label={vault.name}>
            <h4>{vault.name}</h4>
            <p>{vault.holds === null ? t('audio.unreadable') : t('audio.what', { type: capital(vault.type ?? ''), holds: vault.holds })}</p>
            {!!vault.missing && <p className={css.muted}>{t('audio.missing', { count: vault.missing.toLocaleString() })}</p>}
            <div className={css.actions}>
              {TASKS.map(({ task, name }) => (
                <button key={task} type="button" className={css.button} disabled={busy.some(one => one.task === task) || (task === 'lookup' && vault.looks_up === false && vault.holds !== null)} aria-describedby={`caixa-audio-${task}`} onClick={() => void start(task, vault.name)}>
                  {t(name)}<span className="sr-only"> {vault.name}</span>
                </button>
              ))}
            </div>
            {busy.length > 0 && <p className={css.muted}>{t(busy.every(one => one.task === 'lookup') ? 'audio.lookup.busy' : 'audio.busy')}</p>}
            {vault.looks_up === false && vault.holds !== null && <p className={css.muted}>{t('audio.lookup.off')}</p>}
          </div>
        )
      })}
      {started && running.size === 0 && <p role="status">{t('photos.started')}</p>}
      {failure && <p className={css.error} role="alert">{t('common.error', { message: failure })}</p>}
      {TASKS.map(({ task, name, help }) => <p key={task} id={`caixa-audio-${task}`} className={css.help}><strong>{t(name)}:</strong> {t(help)}</p>)}
    </div>
  )
}
