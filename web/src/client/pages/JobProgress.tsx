import { useEffect, useRef } from 'react'
import type { Job } from '../api.ts'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import css from '../caixa.module.css'

const FINISHED = new Set(['done', 'failed', 'cancelled', 'interrupted'])

/** Where a job a section started has got to, in the section itself: what it is on, "37 of 201", a bar, Cancel, and
 * the way to its details in Jobs. When the job ends `onDone` hears of it once, so the section can read again. */
export function JobProgress({ jobId, onDone, onShowJob }: { jobId: number | undefined; onDone: (job: Job) => void; onShowJob: (id: number) => void }) {
  const t = useT()
  const store = useStore()
  const { jobs } = useCaixa()
  const job = jobId === undefined ? undefined : jobs.find(known => known.id === jobId)
  const told = useRef<number | undefined>(undefined)
  useEffect(() => { if (jobId !== undefined && !job) void store.refreshJobs() }, [jobId, job, store])
  useEffect(() => {
    if (job && FINISHED.has(job.status) && told.current !== job.id) { told.current = job.id; onDone(job) }
  }, [job, onDone])
  if (!job) return null
  const failed = job.status === 'failed' || job.status === 'interrupted'
  if (FINISHED.has(job.status)) return failed ? <p className={css.error} role="alert">{t('mt.progress.failed', { message: job.error ?? job.status })}</p> : null
  const known = job.total !== null && job.total > 0
  return (
    <div role="status" aria-label={t('mt.progress')}>
      {job.status === 'queued' || (!job.message && !known)
        ? <span>{t('mt.progress.waiting')}</span>
        : <span>{job.message}{known && <> <strong>{t('mt.progress.counts', { current: job.current, total: job.total ?? 0 })}</strong></>}</span>}
      {known && <progress role="progressbar" max={job.total ?? 0} value={job.current} aria-valuenow={job.current} aria-valuemax={job.total ?? 0} />}
      {' '}<button type="button" className={css.link} onClick={() => void store.api.cancel(job.id)}>{t('mt.progress.cancel')}</button>
      {' '}<button type="button" className={css.link} onClick={() => onShowJob(job.id)}>{t('mt.progress.details')}</button>
    </div>
  )
}
