import { defaultPeriod, formatDate, formatMoney, formatMonth, toIsoDate } from './format';

describe('format', () => {
  it('formats money with the configured currency', () => {
    expect(formatMoney(1234.5)).toBe('R$1,234.50');
  });

  it('formats calendar dates without shifting the day', () => {
    expect(formatDate('2025-01-01')).toBe('Jan 1, 2025');
    expect(formatMonth('2025-04-01')).toBe('Apr 2025');
  });

  it('builds a one year default period ending today', () => {
    const today = new Date(2025, 4, 15);
    expect(toIsoDate(today)).toBe('2025-05-15');
    expect(defaultPeriod(today)).toEqual({ start: '2024-05-15', end: '2025-05-15' });
  });
});
