import { useState } from 'react'
import { useCaixa, useT } from '../hooks.tsx'
import { ImproveSection } from './ImproveSection.tsx'
import { LeftoversSection } from './LeftoversSection.tsx'
import css from '../caixa.module.css'

type Section = 'leftovers' | 'improve'

/** The maintenance page: two jobs, each a guided path. **Name leftover PDFs** works on a folder outside Caixa (what an
 * import left behind): look for names, review, rename and import. **Improve PDFs already in Caixa** adds text (OCR), a
 * summary the person kept, or a search index, for the identities they choose. Both stay mounted, so what is typed and
 * what is running is not lost when the person looks at the other. */
export function MaintenancePage({ onShowJob }: { onShowJob: (id: number) => void }) {
  const t = useT()
  const { readOnly } = useCaixa()
  const [section, setSection] = useState<Section>('leftovers')
  const tab = (which: Section, label: string) => (
    <button type="button" role="tab" aria-selected={section === which} className={`${css.tab} ${section === which ? css.tabActive : ''}`} onClick={() => setSection(which)}>{label}</button>
  )
  return (
    <div>
      <p className={css.muted}>{t('mt.lead')}</p>
      {readOnly && <p className={css.banner}>{t('mt.readOnly')}</p>}
      <div className={css.nav} role="tablist" aria-label={t('mt.sections')}>
        {tab('leftovers', t('mt.section.leftovers'))}
        {tab('improve', t('mt.section.improve'))}
      </div>
      <div hidden={section !== 'leftovers'}><LeftoversSection onShowJob={onShowJob} /></div>
      <div hidden={section !== 'improve'}><ImproveSection onShowJob={onShowJob} /></div>
    </div>
  )
}
