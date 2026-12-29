/**
 * The options form, drawn from a collector's JSON Schema: no collector-specific code, so a new
 * collector appears in the wizard with its form already made.
 *
 * Supported (what the worker validates): string, integer, number, boolean, `enum`, `minimum`,
 * `maximum`, `default`, `title`, `description`; and `x-labels` (words for a choice) and
 * `x-unavailable` (choices that cannot be picked now, and why); `x-hidden` (an option for other tools: not shown);
 * `required` (an answer is needed), `x-when` (asked only when another option has one of some values) and
 * `x-suggested` (a text that is filled in by the answer to another option).
 */

import type { OptionSpec, OptionsSchema } from './api.ts'

export type FieldKind = 'text' | 'number' | 'checkbox' | 'select'

export interface Field {
  readonly name: string
  readonly kind: FieldKind
  /** The schema's title, or the option's own name when it has none. */
  readonly label: string
  readonly help: string
  readonly integer: boolean
  /** A text option that names a file on this computer, so the form offers to browse for it. */
  readonly picker: boolean
  readonly min?: number
  readonly max?: number
  readonly choices: readonly string[]
  /** Words for each choice. */
  readonly labels: Readonly<Record<string, string>>
  /** Choices that cannot be picked now, and why. */
  readonly unavailable: Readonly<Record<string, string>>
  readonly default: string | number | boolean | undefined
  /** It has no default, and an answer is needed. */
  readonly required: boolean
  /** What it may well be, by the answer to another field. */
  readonly suggested?: { readonly option: string; readonly names: Readonly<Record<string, string>> }
  /** Asked only when another field has one of these values. */
  readonly when?: { readonly option: string; readonly is: readonly string[] }
}

export type FormValues = Record<string, string | boolean>

export function fields(schema: OptionsSchema): Field[] {
  return Object.entries(schema.properties).filter(([, spec]) => !spec['x-hidden']).map(([name, spec]) => field(name, spec, schema.required?.includes(name) ?? false))
}

/** Whether a field is asked, with these answers to the others. */
export function isAsked(f: Field, values: FormValues): boolean {
  return !f.when || f.when.is.includes(String(values[f.when.option] ?? ''))
}

function field(name: string, spec: OptionSpec, required: boolean): Field {
  const kind: FieldKind = spec.enum ? 'select' : spec.type === 'boolean' ? 'checkbox'
    : spec.type === 'integer' || spec.type === 'number' ? 'number' : 'text'
  return {
    name, kind, label: spec.title ?? name, help: spec.description ?? '',
    integer: spec.type === 'integer', picker: kind === 'text' && spec['x-picker'] === 'file', min: spec.minimum, max: spec.maximum,
    choices: (spec.enum ?? []).map(String), labels: spec['x-labels'] ?? {}, unavailable: spec['x-unavailable'] ?? {},
    default: spec.default, required, when: spec['x-when'], suggested: spec['x-suggested'],
  }
}

/** The form after an answer: a name that was only suggested follows it, and one that a person typed stays. */
export function answer(list: readonly Field[], values: FormValues, name: string, value: string | boolean): FormValues {
  const after: FormValues = { ...values, [name]: value }
  for (const { name: other, suggested } of list) {
    if (suggested?.option !== name) continue
    const before = suggested.names[String(values[name] ?? '')] ?? ''
    if (String(values[other] ?? '') === before) after[other] = suggested.names[String(value)] ?? ''
  }
  return after
}

/** What each field shows before anyone touches it: the schema's default. */
export function initialValues(list: readonly Field[], current: Readonly<Record<string, unknown>> = {}): FormValues {
  return Object.fromEntries(list.map((f) => {
    const value = current[f.name] ?? f.default
    return [f.name, f.kind === 'checkbox' ? value === true : value === undefined ? '' : String(value)]
  }))
}

export interface Problem {
  readonly key: 'form.needed' | 'form.whole' | 'form.number' | 'form.atLeast' | 'form.atMost'
  readonly values: Readonly<Record<string, string | number>>
}

/**
 * The options to send: only what differs from the defaults (so a job records what was chosen), typed
 * as the schema says. A blank number or text means "the default". Problems are per field.
 *
 * With `baseline` (a settings page: what is saved now), "differs" is measured from those values
 * instead, so a setting changed back to its default is still sent.
 */
export function toOptions(
  list: readonly Field[],
  values: FormValues,
  baseline: Readonly<Record<string, unknown>> = {},
): { options: Record<string, unknown>; problems: Record<string, Problem> } {
  const options: Record<string, unknown> = {}
  const problems: Record<string, Problem> = {}
  for (const f of list) {
    if (!isAsked(f, values)) continue
    const raw = values[f.name]
    if (f.kind === 'checkbox') {
      if (raw !== ((baseline[f.name] ?? f.default) === true)) options[f.name] = raw === true
      continue
    }
    const text = String(raw ?? '').trim()
    if (f.required && text === '') { problems[f.name] = { key: 'form.needed', values: { name: f.label } }; continue }
    if (f.kind === 'number') {
      if (text === '') continue
      const n = Number(text)
      if (!Number.isFinite(n)) { problems[f.name] = { key: 'form.number', values: { name: f.label } }; continue }
      if (f.integer && !Number.isInteger(n)) { problems[f.name] = { key: 'form.whole', values: { name: f.label } }; continue }
      if (f.min !== undefined && n < f.min) { problems[f.name] = { key: 'form.atLeast', values: { name: f.label, min: f.min } }; continue }
      if (f.max !== undefined && n > f.max) { problems[f.name] = { key: 'form.atMost', values: { name: f.label, max: f.max } }; continue }
      if (n !== (baseline[f.name] ?? f.default)) options[f.name] = n
      continue
    }
    const base = baseline[f.name] ?? f.default
    const fallback = base === undefined ? '' : String(base)
    if (text !== fallback) options[f.name] = text
  }
  return { options, problems }
}
