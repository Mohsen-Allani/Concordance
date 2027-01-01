/* How values are displayed: quantities and rates without useless zeros ("4.000" -> "4"),
 * amounts with three decimals ("37.5" -> "37.500"). The API sends numbers as strings. */

const EMPTY = '—';
const isEmpty = (v) => v === null || v === undefined || v === '';

function stripZeros(v) {
  let t = String(v);
  if (t.includes('.')) t = t.replace(/0+$/, '').replace(/\.$/, '');
  return t;
}

export function fmtQty(v) {
  if (isEmpty(v)) return EMPTY;
  return stripZeros(v);
}

export function fmtMoney(v) {
  if (isEmpty(v)) return EMPTY;
  const n = parseFloat(v);
  if (Number.isNaN(n)) return String(v);
  const [whole, decimals] = Math.abs(n).toFixed(3).split('.');
  const groups = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return `${n < 0 ? '−' : ''}${groups}.${decimals}`;
}

export function fmtRate(v) {
  if (isEmpty(v)) return EMPTY;
  return stripZeros(v);
}

export function fmtSigned(v, formatter = fmtMoney) {
  const n = parseFloat(v);
  if (Number.isNaN(n)) return EMPTY;
  if (n === 0) return formatter(0);
  return `${n > 0 ? '+' : '−'}${formatter(Math.abs(n))}`;
}

export function fmtDate(iso) {
  if (!iso) return EMPTY;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  return d.toLocaleDateString('en-GB', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

export function fmtDateTime(iso) {
  if (!iso) return EMPTY;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  return `${fmtDate(iso)} · ${d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}`;
}

export function fmtRelative(iso) {
  if (!iso) return EMPTY;
  const d = new Date(iso);
  const diff = (Date.now() - d.getTime()) / 1000;
  if (Number.isNaN(diff)) return EMPTY;
  if (diff < 60) return 'just now';
  if (diff < 3600) return `${Math.floor(diff / 60)} min ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)} h ago`;
  if (diff < 7 * 86400) return `${Math.floor(diff / 86400)} d ago`;
  return fmtDate(iso);
}

export function fmtPercent(v, digits = 0) {
  if (v === null || v === undefined || Number.isNaN(v)) return EMPTY;
  return `${(v * 100).toFixed(digits).replace('.', ',')} %`;
}

export function fmtBytes(n) {
  if (!n && n !== 0) return EMPTY;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export function plural(n, singular, pluralForm) {
  return `${n} ${n === 1 ? singular : pluralForm || `${singular}s`}`;
}
