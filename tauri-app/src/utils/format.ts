const intFmt = new Intl.NumberFormat('id-ID');
const dec1Fmt = new Intl.NumberFormat('id-ID', {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});
const dec2Fmt = new Intl.NumberFormat('id-ID', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function fmtInt(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return intFmt.format(Math.round(value));
}

export function fmtDec1(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return dec1Fmt.format(value);
}

export function fmtDec2(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return dec2Fmt.format(value);
}

export function fmtSigned(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  if (value > 0) return `+${intFmt.format(value)}`;
  if (value < 0) return `−${intFmt.format(Math.abs(value))}`;
  return '0';
}

const dateTimeFmt = new Intl.DateTimeFormat('id-ID', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
  timeZone: 'Asia/Makassar',
});

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) {
    return iso.slice(0, 16).replace('T', ' ');
  }
  const parts = dateTimeFmt.formatToParts(parsed);
  const get = (type: Intl.DateTimeFormatPartTypes) => parts.find((p) => p.type === type)?.value ?? '';
  return `${get('day')} ${get('month')} ${get('year')}, ${get('hour')}:${get('minute')} WITA`;
}

export function titleCase(name: string): string {
  return (name || '')
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export const TMS_LABELS = [
  'Meninggal',
  'Ganda',
  'Di Bawah Umur',
  'Pindah Domisili',
  'WNA',
  'TNI',
  'Polri',
  'TPS Tdk Sesuai',
] as const;

export const DIS_LABELS = [
  'Fisik',
  'Intelektual',
  'Mental',
  'Wicara',
  'Rungu',
  'Netra',
] as const;
