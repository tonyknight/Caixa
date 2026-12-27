import { useId, useState } from 'react'
import { isAsked, type Field, type FormValues, type Problem } from '../options-form.ts'
import { useT } from '../hooks.tsx'
import { FilePicker } from './FilePicker.tsx'
import css from '../caixa.module.css'

/** A form drawn from `fields` (see options-form.ts); it keeps no state of its own. */
export function OptionsForm({
  fields, values, problems, onChange,
}: {
  fields: readonly Field[]
  values: FormValues
  problems: Readonly<Record<string, Problem>>
  onChange: (name: string, value: string | boolean) => void
}) {
  const t = useT()
  const prefix = useId()
  const [browsing, setBrowsing] = useState<string | undefined>()
  return (
    <div>
      {fields.filter(f => isAsked(f, values)).map((f) => {
        const id = `${prefix}-${f.name}`
        const problem = problems[f.name]
        const message = problem ? t(problem.key, problem.values) : undefined
        const described = [f.help ? `${id}-help` : '', message ? `${id}-problem` : ''].filter(Boolean).join(' ') || undefined
        const note = <>
          {f.help && <span id={`${id}-help`} className={css.help}>{f.help}</span>}
          {message && <p id={`${id}-problem`} className={css.problem} role="alert">{message}</p>}
        </>
        if (f.kind === 'checkbox') {
          return (
            <div key={f.name}>
              <label className={css.check} htmlFor={id}>
                <input id={id} type="checkbox" checked={values[f.name] === true} aria-describedby={described}
                       onChange={event => onChange(f.name, event.target.checked)} />
                <span>{f.label}</span>
              </label>
              {note}
            </div>
          )
        }
        return (
          <div key={f.name}>
            <label className={css.field} htmlFor={id}>{f.label}</label>
            {note}
            {f.kind === 'select' ? (
              <select id={id} className={css.select} value={String(values[f.name] ?? '')} aria-describedby={described}
                      onChange={event => onChange(f.name, event.target.value)}>
                {f.required && f.default === undefined && <option value="" disabled>{t('form.choose')}</option>}
                {f.choices.map(choice => (
                  <option key={choice} value={choice} disabled={choice in f.unavailable} title={f.unavailable[choice]}>{f.labels[choice] ?? choice}</option>
                ))}
              </select>
            ) : (
              <input id={id} className={css.input} type={f.kind === 'number' ? 'number' : 'text'} value={String(values[f.name] ?? '')}
                     min={f.min} max={f.max} step={f.integer ? 1 : 'any'} aria-invalid={problem ? true : undefined} aria-describedby={described}
                     onChange={event => onChange(f.name, event.target.value)} />
            )}
            {f.kind === 'select' && Object.values(f.unavailable).map(why => <p key={why} className={css.help}>{why}</p>)}
            {f.picker && (
              <>
                <button type="button" className={css.button} aria-expanded={browsing === f.name} onClick={() => setBrowsing(browsing === f.name ? undefined : f.name)}>{t('import.input.browse')}</button>
                {browsing === f.name && <FilePicker onPick={(path) => { onChange(f.name, path); setBrowsing(undefined) }} />}
              </>
            )}
          </div>
        )
      })}
    </div>
  )
}
