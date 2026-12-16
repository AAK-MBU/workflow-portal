/**
 * Overview UI state: URL <-> state, the body sent to the BFF, sorting and
 * filter merge rules (K1.8–K1.15). Pure functions, unit tested in state.test.ts.
 *
 * Filters and sorting live in the URL (K1.15). The search text never does
 * (R9): it is only sent in the POST body.
 */

export type SortDirection = 'asc' | 'desc';
export type PeriodField = 'created' | 'started' | 'finished';
export type Period = { field: PeriodField; from?: string; to?: string };

export type UiState = {
	quick: number | null;
	runStatus: string[];
	period: Period | null;
	failedAt: string | null;
	processes: number[];
	meta: Record<string, string[]>;
	q: string;
	orderBy: string | null;
	dir: SortDirection | null;
	page: number;
};

export type QuickFilterCfg = {
	index: number;
	label: string;
	tone: string;
	sets_run_status: boolean;
	is_failed: boolean;
};

export const RUN_STATUSES = ['pending', 'running', 'completed', 'failed', 'cancelled'] as const;
const PERIOD_FIELDS: PeriodField[] = ['created', 'started', 'finished'];
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

export function emptyState(): UiState {
	return {
		quick: null,
		runStatus: [],
		period: null,
		failedAt: null,
		processes: [],
		meta: {},
		q: '',
		orderBy: null,
		dir: null,
		page: 1
	};
}

function int(value: string | null): number | null {
	if (value === null || !/^\d+$/.test(value)) return null;
	return parseInt(value, 10);
}

/** URL -> state. ``dims`` are the configured meta dimensions (``meta.enhed``). */
export function parseUrl(params: URLSearchParams, dims: string[] = []): UiState {
	const s = emptyState();
	s.quick = int(params.get('quick'));
	s.runStatus = (params.get('status') ?? '')
		.split(',')
		.filter((v) => (RUN_STATUSES as readonly string[]).includes(v));
	const period = params.get('period');
	if (period) {
		const [field, from, to] = period.split(':');
		if (PERIOD_FIELDS.includes(field as PeriodField)) {
			const p: Period = { field: field as PeriodField };
			if (from && ISO_DATE.test(from)) p.from = from;
			if (to && ISO_DATE.test(to)) p.to = to;
			if (p.from || p.to) s.period = p;
		}
	}
	const failedAt = params.get('failed_at');
	s.failedAt = failedAt && /^\d+$/.test(failedAt) ? failedAt : null;
	s.processes = (params.get('wf') ?? '')
		.split(',')
		.map((v) => int(v))
		.filter((v): v is number => v !== null);
	for (const dim of dims) {
		const values = params.getAll(dim).filter(Boolean);
		if (values.length) s.meta[dim] = values;
	}
	const sort = params.get('sort');
	if (sort && /^[\w.:-]{1,100}$/.test(sort)) {
		s.orderBy = sort;
		const dir = params.get('dir');
		s.dir = dir === 'asc' || dir === 'desc' ? dir : 'asc';
	}
	s.page = int(params.get('page')) ?? 1;
	if (s.page < 1) s.page = 1;
	return s;
}

/** State -> URL. The search text is never written (R9). */
export function toUrl(state: UiState, base: URL, dims: string[] = []): URL {
	const url = new URL(base);
	const set = (name: string, value: string | null) => {
		if (value === null || value === '') url.searchParams.delete(name);
		else url.searchParams.set(name, value);
	};
	url.searchParams.delete('q');
	set('quick', state.quick === null ? null : String(state.quick));
	set('status', state.runStatus.join(','));
	set(
		'period',
		state.period && (state.period.from || state.period.to)
			? `${state.period.field}:${state.period.from ?? ''}:${state.period.to ?? ''}`
			: null
	);
	set('failed_at', state.failedAt);
	set('wf', state.processes.join(','));
	for (const dim of dims) {
		url.searchParams.delete(dim);
		for (const v of state.meta[dim] ?? []) url.searchParams.append(dim, v);
	}
	set('sort', state.orderBy);
	set('dir', state.orderBy ? (state.dir ?? 'asc') : null);
	set('page', state.page > 1 ? String(state.page) : null);
	return url;
}

/** The JSON body for the BFF's data/counts routes. */
export function toBody(state: UiState, minSearch: number | null): Record<string, unknown> {
	const body: Record<string, unknown> = { page: state.page };
	if (state.quick !== null) body.quick = state.quick;
	if (state.runStatus.length) body.run_status = state.runStatus;
	if (state.period && (state.period.from || state.period.to)) {
		body.period = { field: state.period.field, from: state.period.from ?? null, to: state.period.to ?? null };
	}
	if (state.failedAt) body.failed_at = state.failedAt;
	if (state.processes.length) body.processes = state.processes;
	const meta = Object.fromEntries(Object.entries(state.meta).filter(([, v]) => v.length));
	if (Object.keys(meta).length) body.meta = meta;
	const q = state.q.trim();
	if (minSearch !== null && q.length >= minSearch) body.q = q;
	if (state.orderBy) {
		body.order_by = state.orderBy;
		body.sort_direction = state.dir ?? 'asc';
	}
	return body;
}

// --- sorting (K1.14) ---------------------------------------------------------------

/** Metadata header click: ascending -> descending -> back to the default sort. */
export function cycleMetaSort(state: UiState, field: string): UiState {
	let orderBy: string | null = field;
	let dir: SortDirection | null = 'asc';
	if (state.orderBy === field) {
		if ((state.dir ?? 'asc') === 'asc') dir = 'desc';
		else {
			orderBy = null;
			dir = null;
		}
	}
	return { ...state, orderBy, dir, page: 1 };
}

export function stepSortKey(stepId: string | number, field: string): string {
	return `step:${stepId}.${field}`;
}

export function parseStepSort(orderBy: string | null): { stepId: string; field: string } | null {
	const m = orderBy?.match(/^step:(\d+)\.(status|started_at|finished_at)$/);
	return m ? { stepId: m[1], field: m[2] } : null;
}

/** Step menu: picking the selected field again flips the direction. */
export function pickStepSort(state: UiState, stepId: string | number, field: string): UiState {
	const key = stepSortKey(stepId, field);
	if (state.orderBy === key) {
		return { ...state, dir: (state.dir ?? 'asc') === 'asc' ? 'desc' : 'asc', page: 1 };
	}
	return { ...state, orderBy: key, dir: 'asc', page: 1 };
}

export function clearSort(state: UiState): UiState {
	return { ...state, orderBy: null, dir: null, page: 1 };
}

// --- filter merge rules (K1.8–K1.12) -------------------------------------------------

/** Pick a quick filter (null = "Alle"). A filter that sets run_status replaces
 * the Tilpas filter's run_status (K1.9); "Fejlet i" only lives with Fejlet (K1.8). */
export function selectQuick(state: UiState, quick: QuickFilterCfg | null): UiState {
	return {
		...state,
		quick: quick ? quick.index : null,
		runStatus: quick?.sets_run_status ? [] : state.runStatus,
		failedAt: quick?.is_failed ? state.failedAt : null,
		page: 1
	};
}

export type Draft = { runStatus: string[]; period: Period | null };

/** Apply the Tilpas filter panel. Its run_status replaces a quick filter's (K1.9). */
export function applyDraft(state: UiState, draft: Draft, quickFilters: QuickFilterCfg[]): UiState {
	const quick = state.quick === null ? null : quickFilters.find((q) => q.index === state.quick) ?? null;
	const dropQuick = draft.runStatus.length > 0 && quick?.sets_run_status;
	return {
		...state,
		runStatus: [...draft.runStatus],
		period: draft.period && (draft.period.from || draft.period.to) ? { ...draft.period } : null,
		quick: dropQuick ? null : state.quick,
		failedAt: dropQuick ? null : state.failedAt,
		page: 1
	};
}

/** Workflow dropdown: switching workflow type resets "Fejlet i" and step sorting. */
export function setProcesses(state: UiState, processes: number[]): UiState {
	const stepSorted = parseStepSort(state.orderBy) !== null;
	return {
		...state,
		processes: [...processes],
		failedAt: null,
		orderBy: stepSorted ? null : state.orderBy,
		dir: stepSorted ? null : state.dir,
		page: 1
	};
}

export function setMeta(state: UiState, dim: string, values: string[]): UiState {
	const meta = { ...state.meta, [dim]: [...values] };
	if (!values.length) delete meta[dim];
	return { ...state, meta, page: 1 };
}

export function setSearch(state: UiState, q: string): UiState {
	return { ...state, q, page: 1 };
}

export function activeCustomCount(state: UiState): number {
	return (state.runStatus.length ? 1 : 0) + (state.period && (state.period.from || state.period.to) ? 1 : 0);
}

export type Chip = { key: string; label: string };

export const STATUS_LABELS: Record<string, string> = {
	pending: 'Afventer',
	running: 'Kører',
	completed: 'Gennemført',
	failed: 'Fejlet',
	cancelled: 'Annulleret'
};

export const PERIOD_LABELS: Record<PeriodField, string> = {
	created: 'Oprettet',
	started: 'Startet',
	finished: 'Afsluttet'
};

function fmtDate(iso: string): string {
	const [y, m, d] = iso.split('-');
	return `${d}.${m}.${y}`;
}

export function chips(
	state: UiState,
	opts: {
		quickFilters: QuickFilterCfg[];
		processLabels?: Record<string, string>;
		dimLabels?: Record<string, string>;
		stepLabels?: Record<string, string>;
	}
): Chip[] {
	const out: Chip[] = [];
	if (state.quick !== null) {
		const q = opts.quickFilters.find((f) => f.index === state.quick);
		if (q) out.push({ key: 'quick', label: q.label });
	}
	if (state.failedAt) {
		out.push({ key: 'failed_at', label: `Fejlet i: ${opts.stepLabels?.[state.failedAt] ?? state.failedAt}` });
	}
	for (const s of state.runStatus) out.push({ key: `status:${s}`, label: `Status: ${STATUS_LABELS[s] ?? s}` });
	if (state.period && (state.period.from || state.period.to)) {
		const p = state.period;
		const range = p.from && p.to ? `${fmtDate(p.from)}–${fmtDate(p.to)}` : p.from ? `fra ${fmtDate(p.from)}` : `til ${fmtDate(p.to!)}`;
		out.push({ key: 'period', label: `${PERIOD_LABELS[p.field]} ${range}` });
	}
	for (const id of state.processes) {
		out.push({ key: `wf:${id}`, label: `Workflow: ${opts.processLabels?.[String(id)] ?? id}` });
	}
	for (const [dim, values] of Object.entries(state.meta)) {
		for (const v of values) out.push({ key: `meta:${dim}:${v}`, label: `${opts.dimLabels?.[dim] ?? dim}: ${v}` });
	}
	if (state.q.trim()) out.push({ key: 'q', label: `Søgning: ${state.q.trim()}` });
	return out;
}

export function removeChip(state: UiState, key: string): UiState {
	const s: UiState = { ...state, page: 1 };
	if (key === 'quick') return { ...s, quick: null, failedAt: null };
	if (key === 'failed_at') return { ...s, failedAt: null };
	if (key === 'period') return { ...s, period: null };
	if (key === 'q') return { ...s, q: '' };
	if (key.startsWith('status:')) return { ...s, runStatus: s.runStatus.filter((v) => v !== key.slice(7)) };
	if (key.startsWith('wf:')) return setProcesses(s, s.processes.filter((p) => String(p) !== key.slice(3)));
	if (key.startsWith('meta:')) {
		// dims never contain ':' (meta.<field>); the value may
		const rest = key.slice(5);
		const dim = rest.slice(0, rest.indexOf(':'));
		const value = rest.slice(rest.indexOf(':') + 1);
		return setMeta(s, dim, (s.meta[dim] ?? []).filter((v) => v !== value));
	}
	return s;
}

/** "Ryd alle": every filter and the search go, "Alle" is selected (K1.12). Sorting stays. */
export function clearAll(state: UiState): UiState {
	return { ...emptyState(), orderBy: state.orderBy, dir: state.dir };
}

export function hasFilters(state: UiState): boolean {
	return (
		state.quick !== null ||
		state.runStatus.length > 0 ||
		state.period !== null ||
		state.failedAt !== null ||
		state.processes.length > 0 ||
		Object.keys(state.meta).length > 0 ||
		state.q.trim() !== ''
	);
}
