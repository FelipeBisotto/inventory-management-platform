const LOCALE = import.meta.env.VITE_LOCALE ?? 'en-US';
const CURRENCY = import.meta.env.VITE_CURRENCY ?? 'BRL';

const money = new Intl.NumberFormat(LOCALE, { style: 'currency', currency: CURRENCY });
const integer = new Intl.NumberFormat(LOCALE);
const compactMoney = new Intl.NumberFormat(LOCALE, {
  style: 'currency',
  currency: CURRENCY,
  notation: 'compact',
  maximumFractionDigits: 1,
});

export const formatMoney = (value: number): string => money.format(value);
export const formatCompactMoney = (value: number): string => compactMoney.format(value);
export const formatInteger = (value: number): string => integer.format(value);

/** Formats an API timestamp (ISO 8601) in the user's time zone. */
export const formatDateTime = (iso: string): string =>
  new Date(iso).toLocaleString(LOCALE, { dateStyle: 'medium', timeStyle: 'short' });

/** Parses "YYYY-MM-DD" as a local calendar date (no shift by the user's time zone). */
const parseIsoDate = (isoDate: string): Date => {
  const [year = 1970, month = 1, day = 1] = isoDate.split('-').map(Number);
  return new Date(year, month - 1, day);
};

export const formatDate = (isoDate: string): string =>
  parseIsoDate(isoDate).toLocaleDateString(LOCALE, { dateStyle: 'medium' });

/** "2025-04-01" -> "Apr 2025" */
export const formatMonth = (isoDate: string): string =>
  parseIsoDate(isoDate).toLocaleDateString(LOCALE, { month: 'short', year: 'numeric' });

/** Local calendar date as "YYYY-MM-DD", the format of <input type="date">. */
export const toIsoDate = (date: Date): string => {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
};

export const defaultPeriod = (today = new Date()): { start: string; end: string } => {
  const start = new Date(today);
  start.setFullYear(today.getFullYear() - 1);
  return { start: toIsoDate(start), end: toIsoDate(today) };
};
