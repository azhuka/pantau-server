import { describe, expect, it } from 'vitest'
import { formatBytes, formatIncidentDuration, formatIncidentTime, formatRelativeTime } from '../utils/formatters'

describe('formatters edge cases', () => {
  it('handles negative, zero, sub-byte, and PB values safely in formatBytes', () => {
    expect(formatBytes(0)).toBe('0 B')
    expect(formatBytes(-1024)).toBe('0 B')
    expect(formatBytes(0.5)).toBe('0.5 B')
    expect(formatBytes(1024 ** 5)).toBe('1 PB')
  })

  it('returns fallback dash for invalid date strings instead of NaN', () => {
    expect(formatIncidentTime('not-a-date')).toBe('-')
    expect(formatRelativeTime('not-a-date')).toBe('-')
    expect(formatIncidentDuration('not-a-date')).toBe('-')
  })
})
