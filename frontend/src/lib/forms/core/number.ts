/** Danish number entry (B.9): "12.500,75" on screen, 12500.75 in formData. */

export interface NumberFormat {
	integer: boolean;
	/** Fixed number of decimals shown after blur (formattedNumber `decimals`). */
	decimals?: number;
	allowNegative: boolean;
}

/** Keeps only characters that can be part of a number and normalises grouping while typing. */
export function sanitizeNumberInput(raw: string, f: NumberFormat): string {
	const neg = f.allowNegative && /^\s*-/.test(raw);
	let t = raw.replace(/[^\d,]/g, '');
	const i = t.indexOf(',');
	let int = i < 0 ? t : t.slice(0, i);
	let dec: string | null = i < 0 ? null : t.slice(i + 1).replace(/,/g, '');
	if (f.integer || f.decimals === 0) dec = null;
	else if (dec != null && f.decimals != null) dec = dec.slice(0, f.decimals);
	int = int.replace(/^0+(?=\d)/, '');
	const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
	t = (neg ? '-' : '') + grouped + (dec != null ? ',' + dec : '');
	return t;
}

/** "12.500,75" -> 12500.75; "" or "-" -> undefined. */
export function parseDanishNumber(s: string): number | undefined {
	const t = String(s ?? '').replace(/\./g, '').replace(/\s/g, '').replace(',', '.');
	if (t === '' || t === '-' || t === '.' || t === '-.') return undefined;
	const n = Number(t.replace(/\.$/, ''));
	return Number.isFinite(n) ? n : undefined;
}

export function formatDanishNumber(v: unknown, f: NumberFormat): string {
	if (typeof v !== 'number' || !Number.isFinite(v)) return v == null ? '' : String(v);
	const min = f.decimals ?? 0;
	const max = f.integer ? 0 : (f.decimals ?? 20);
	return new Intl.NumberFormat('da-DK', {
		minimumFractionDigits: f.integer ? 0 : min,
		maximumFractionDigits: Math.max(min, max),
		useGrouping: true
	}).format(v);
}
