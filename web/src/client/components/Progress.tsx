import { useEffect, useRef, useState } from 'react'
import type { Step } from '../api.ts'
import { useT } from '../hooks.tsx'
import type { CaixaKey } from '../locales.ts'
import css from '../caixa.module.css'

/** The stages an import goes through, in order (a preview stops after `linking`). */
export const IMPORT_STAGES = ['preparing', 'importing', 'linking', 'filing', 'rendering', 'syncing'] as const
/** Stages an import has only when asked for, and the stage each one follows. */
const OPTIONAL_STAGES: Readonly<Record<string, string>> = {
  transcribing: 'preparing', translating: 'linking', reading: 'opening', comparing: 'reading', converting: 'importing', covers: 'importing', stills: 'copying', measuring: 'importing',
}
export const PREVIEW_STAGES = ['preparing', 'importing', 'linking'] as const
/** Photos come from a folder, not an export, and go through steps of their own. */
export const PHOTO_STAGES = ['looking', 'importing', 'faces', 'maps', 'linking', 'rendering'] as const
/** Audio and video too: a whole vault is only copied, so the other steps join the list when they are seen. */
export const AUDIO_STAGES = ['opening', 'importing', 'rendering'] as const
export const VIDEO_STAGES = ['opening', 'copying', 'rendering'] as const
const VAULT_PREVIEW = ['opening'] as const
/** Notes are read first, all of them, and then copied. */
export const NOTE_STAGES = ['reading', 'importing', 'storing', 'rendering'] as const
/** The stages that are counted in bytes: their message says how many, in words (see `caixa.vaults.importer`). */
const IN_BYTES = new Set(['copying'])

/** The stages of an importer's import, or of its preview. */
export function stagesOf(collector: string | null | undefined, preview = false): readonly string[] {
  if (collector === 'photos') return preview ? PHOTO_STAGES.slice(0, 2) : PHOTO_STAGES
  if (collector === 'audio') return preview ? VAULT_PREVIEW : AUDIO_STAGES
  if (collector === 'video') return preview ? VAULT_PREVIEW : VIDEO_STAGES
  if (collector === 'obsidian') return preview ? NOTE_STAGES.slice(0, 1) : NOTE_STAGES
  return preview ? PREVIEW_STAGES : IMPORT_STAGES
}

/** `75` → "1 min 15 s"; under a minute, just seconds. */
export function duration(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds))
  const minutes = Math.floor(whole / 60)
  if (minutes >= 60) return `${Math.floor(minutes / 60)} h ${minutes % 60} min`
  return minutes ? `${minutes} min ${whole % 60} s` : `${whole} s`
}

/**
 * Where a preview or an import is: the stages with the current one marked, how many of how many,
 * what is being read, a bar, the time so far and (once there is enough to go on) roughly how long is left.
 */
export function ProgressView({ step, stages, startedAt, now = Date.now }: {
  step: Step | undefined
  stages: readonly string[]
  /** When the work began (milliseconds); the time so far counts from here. */
  startedAt: number
  now?: () => number
}) {
  const t = useT()
  const [, tick] = useState(0)
  useEffect(() => {
    const timer = setInterval(() => tick(n => n + 1), 1000)
    return () => clearInterval(timer)
  }, [])
  // Remember when this stage began and where it was then, to judge its speed.
  const seen = useRef<{ stage: string; at: number; current: number } | undefined>(undefined)
  const stage = step?.stage ?? 'starting'
  if (step && seen.current?.stage !== step.stage) seen.current = { stage: step.stage, at: now(), current: step.current }

  // Some stages happen only when asked for (translation, speech-to-text), so each joins the list,
  // after the stage it follows, once it has been seen.
  const extra = useRef(new Set<string>())
  if (stage in OPTIONAL_STAGES) extra.current.add(stage)
  for (const [name, after] of Object.entries(OPTIONAL_STAGES)) {
    if (extra.current.has(name) && stages.includes(after) && !stages.includes(name)) {
      const at = stages.indexOf(after) + 1
      stages = [...stages.slice(0, at), name, ...stages.slice(at)]
    }
  }
  const position = stages.indexOf(stage)
  const counted = step && step.total !== null && step.total > 0
  let left: string | undefined
  if (step && counted && seen.current) {
    const done = step.current - seen.current.current
    const took = (now() - seen.current.at) / 1000
    if (done >= 5 && took >= 3 && step.current < step.total!) left = duration((step.total! - step.current) * (took / done))
  }
  return (
    <div className={css.progressBox}>
      <ol className={css.stages} aria-label={t('progress.steps')}>
        {stages.map((name, index) => (
          <li key={name} className={index < position ? css.stageDone : index === position ? css.stageNow : css.stageNext}
              aria-current={index === position ? 'step' : undefined}>
            {t(`stage.${name}` as CaixaKey)}
          </li>
        ))}
      </ol>
      <p className={css.progressLine}>
        <strong>{t(`stage.${stage}` as CaixaKey)}</strong>
        {counted && !IN_BYTES.has(stage) && <> · {t('progress.count', { current: step!.current.toLocaleString(), total: step!.total!.toLocaleString() })}</>}
        {step?.message ? <> · <span className={css.muted}>{step.message}</span></> : null}
      </p>
      {counted ? <progress className={css.progress} max={step!.total!} value={step!.current} /> : <progress className={css.progress} />}
      <p className={css.muted}>
        {t('progress.elapsed', { time: duration((now() - startedAt) / 1000) })}
        {left && <> · {t('progress.left', { time: left })}</>}
      </p>
    </div>
  )
}
