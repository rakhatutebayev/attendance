/**
 * Date/time formatting helpers
 * Target format: dd.MM.yyyy everywhere (time as HH:mm when needed)
 */
import { format, isValid } from 'date-fns'

type DateInput = string | number | Date | null | undefined

function toDate(value: DateInput): Date | null {
  if (value === null || value === undefined) return null
  const d = value instanceof Date ? value : new Date(value)
  return isValid(d) ? d : null
}

export function formatDate(value: DateInput): string {
  const d = toDate(value)
  if (!d) return '-'
  return format(d, 'dd.MM.yyyy')
}

export function formatTime(value: DateInput): string {
  const d = toDate(value)
  if (!d) return '-'
  return format(d, 'HH:mm')
}

export function formatDateTime(value: DateInput): string {
  const d = toDate(value)
  if (!d) return '-'
  return format(d, 'dd.MM.yyyy HH:mm')
}

