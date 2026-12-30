import { useCaixa, useStore, useT } from './hooks.tsx'
import type { Toast } from './store.ts'
import css from './caixa.module.css'

function Message({ toast }: { toast: Toast }) {
  const t = useT()
  if (toast.kind === 'mail-read') return <>{t('toast.mailReadFailed', { error: toast.error ?? toast.outcome })}</>
  if (toast.kind === 'mail-reduce') return <>{t('toast.mailReduceFailed', { error: toast.error ?? toast.outcome })}</>
  if (toast.kind === 'mail-import') return <>{t('toast.mailImportFailed', { error: toast.error ?? toast.outcome })}</>
  if (toast.kind === 'mail-summarize') return <>{t('toast.mailSummarizeFailed', { error: toast.error ?? toast.outcome })}</>
  if (toast.kind === 'mail-clean') return <>{t('toast.mailCleanFailed', { error: toast.error ?? toast.outcome })}</>
  if (toast.kind === 'audio-lookup') return <>{t('toast.lookupFailed', { error: toast.error ?? toast.outcome })}</>
  if (toast.kind === 'video-lookup') return <>{t('toast.videoLookupFailed', { error: toast.error ?? toast.outcome })}</>
  if (toast.kind.startsWith('video-')) return <>{t('toast.videoFailed', { error: toast.error ?? toast.outcome })}</>
  if (toast.kind.startsWith('audio-')) return <>{t('toast.audioFailed', { error: toast.error ?? toast.outcome })}</>
  if (toast.kind.startsWith('obsidian-')) return <>{t('toast.obsidianFailed', { error: toast.error ?? toast.outcome })}</>
  if (toast.kind.startsWith('photos-')) return <>{t('toast.photosFailed', { error: toast.error ?? toast.outcome })}</>
  if (toast.kind !== 'import') return <>{t('toast.refreshFailed', { error: toast.error ?? '' })}</>
  if (toast.outcome === 'done') return <>{t('toast.done', { name: toast.collector, count: toast.inserted })}</>
  if (toast.outcome === 'failed') return <>{t('toast.failed', { name: toast.collector, error: toast.error ?? '' })}</>
  if (toast.outcome === 'cancelled') return <>{t('toast.cancelled', { name: toast.collector })}</>
  return <>{t('toast.interrupted', { name: toast.collector })}</>
}

/** Notices about imports that ended, wherever you are in Caixa's window. */
export function ToastHost() {
  const { toasts } = useCaixa()
  const store = useStore()
  const t = useT()
  if (toasts.length === 0) return null
  return (
    <div className={css.toasts} role="region" aria-label={t('toast.region')} aria-live="polite">
      {toasts.map(toast => (
        <div key={toast.id} className={`${css.toast} ${toast.outcome === 'failed' ? css.toastBad : ''}`} role="status">
          <p><Message toast={toast} /></p>
          <button type="button" className={css.link} onClick={() => store.dismissToast(toast.id)}>{t('toast.dismiss')}</button>
        </div>
      ))}
    </div>
  )
}
