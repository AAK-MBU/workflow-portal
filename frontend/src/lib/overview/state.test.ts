import { describe, expect, it } from 'vitest';
import {
	applyDraft,
	chips,
	clearAll,
	cycleMetaSort,
	emptyState,
	parseUrl,
	pickStepSort,
	removeChip,
	selectQuick,
	setProcesses,
	toBody,
	toUrl,
	type QuickFilterCfg,
	type UiState
} from './state';

const QF: QuickFilterCfg[] = [
	{ index: 0, label: 'Fejlet', tone: 'failed', sets_run_status: true, is_failed: true },
	{ index: 1, label: 'Kræver handling', tone: 'action_required', sets_run_status: false, is_failed: false }
];
const BASE = new URL('https://pov2.test/group/1/overview/2');
const DIMS = ['meta.enhed'];

describe('URL state (K1.15)', () => {
	it('round-trips filters and sorting', () => {
		const s = {
			...emptyState(),
			quick: 0,
			runStatus: ['failed', 'running'],
			period: { field: 'created' as const, from: '2026-01-01', to: '2026-02-01' },
			failedAt: '502',
			processes: [21, 22],
			meta: { 'meta.enhed': ['Skole A', 'Skole B'] },
			orderBy: 'meta.name',
			dir: 'desc' as const,
			page: 3
		};
		const url = toUrl(s, BASE, DIMS);
		expect(parseUrl(url.searchParams, DIMS)).toEqual({ ...s, q: '' });
	});

	it('never writes the search text to the URL (R9)', () => {
		const url = toUrl({ ...emptyState(), q: '120315-1234' }, new URL(BASE + '?q=old'), DIMS);
		expect(url.searchParams.has('q')).toBe(false);
		expect(url.search).toBe('');
	});

	it('ignores junk', () => {
		const s = parseUrl(new URLSearchParams('quick=x&status=failed,evil&period=bad:1&failed_at=1;drop&page=-2&sort=a b'));
		expect(s).toEqual({ ...emptyState(), runStatus: ['failed'] });
	});
});

describe('body for the BFF', () => {
	it('sends q only from the minimum length (K1.13)', () => {
		expect(toBody({ ...emptyState(), q: 'Em' }, 3).q).toBeUndefined();
		expect(toBody({ ...emptyState(), q: ' Emma ' }, 3).q).toBe('Emma');
		expect(toBody({ ...emptyState(), q: 'Emma' }, null).q).toBeUndefined();
	});
	it('maps state keys', () => {
		const b = toBody({ ...emptyState(), quick: 1, orderBy: 'step:5.status', processes: [22] }, 3);
		expect(b).toEqual({ page: 1, quick: 1, processes: [22], order_by: 'step:5.status', sort_direction: 'asc' });
	});
});

describe('sort cycle (K1.14)', () => {
	it('metadata header: asc, desc, default', () => {
		let s = { ...emptyState(), page: 4 };
		s = cycleMetaSort(s, 'meta.cpr');
		expect([s.orderBy, s.dir, s.page]).toEqual(['meta.cpr', 'asc', 1]);
		s = cycleMetaSort(s, 'meta.cpr');
		expect([s.orderBy, s.dir]).toEqual(['meta.cpr', 'desc']);
		s = cycleMetaSort(s, 'meta.cpr');
		expect([s.orderBy, s.dir]).toEqual([null, null]);
		s = cycleMetaSort(cycleMetaSort(s, 'meta.cpr'), 'meta.name');
		expect([s.orderBy, s.dir]).toEqual(['meta.name', 'asc']);
	});
	it('step menu: pick, flip, other field', () => {
		let s = pickStepSort(emptyState(), 7, 'status');
		expect([s.orderBy, s.dir]).toEqual(['step:7.status', 'asc']);
		s = pickStepSort(s, 7, 'status');
		expect(s.dir).toBe('desc');
		s = pickStepSort(s, 7, 'started_at');
		expect([s.orderBy, s.dir]).toEqual(['step:7.started_at', 'asc']);
	});
});

describe('filter merge (K1.8, K1.9, K1.12)', () => {
	it('quick filter with run_status clears the Tilpas status, failed_at only with Fejlet', () => {
		let s: UiState = { ...emptyState(), runStatus: ['running'], failedAt: '5', quick: 0, page: 2 };
		s = selectQuick(s, QF[1]);
		expect([s.quick, s.runStatus, s.failedAt, s.page]).toEqual([1, ['running'], null, 1]);
		s = selectQuick(s, QF[0]);
		expect([s.quick, s.runStatus]).toEqual([0, []]);
		s = selectQuick(s, null);
		expect(s.quick).toBeNull();
	});
	it('Tilpas status replaces a quick filter that set run_status', () => {
		const s = applyDraft({ ...emptyState(), quick: 0, failedAt: '3' }, { runStatus: ['completed'], period: null }, QF);
		expect([s.quick, s.failedAt, s.runStatus]).toEqual([null, null, ['completed']]);
		const t = applyDraft({ ...emptyState(), quick: 1 }, { runStatus: ['completed'], period: null }, QF);
		expect(t.quick).toBe(1);
	});
	it('switching workflow resets failed_at and step sort only', () => {
		const s = setProcesses({ ...emptyState(), failedAt: '5', orderBy: 'step:5.status', dir: 'desc' }, [22]);
		expect([s.processes, s.failedAt, s.orderBy, s.dir]).toEqual([[22], null, null, null]);
		const t = setProcesses({ ...emptyState(), orderBy: 'meta.name', dir: 'desc' }, []);
		expect([t.orderBy, t.dir]).toEqual(['meta.name', 'desc']);
	});
	it('chips and removal', () => {
		const s = {
			...emptyState(),
			quick: 0,
			runStatus: ['failed'],
			meta: { 'meta.enhed': ['Skole: A'] },
			processes: [21],
			q: 'Emma'
		};
		const c = chips(s, { quickFilters: QF, processLabels: { '21': 'Godkendelsesflow' }, dimLabels: { 'meta.enhed': 'Enhed' } });
		expect(c.map((x) => x.label)).toEqual([
			'Fejlet',
			'Status: Fejlet',
			'Workflow: Godkendelsesflow',
			'Enhed: Skole: A',
			'Søgning: Emma'
		]);
		const r = removeChip(s, 'meta:meta.enhed:Skole: A');
		expect(r.meta).toEqual({});
		expect(removeChip(s, 'wf:21').processes).toEqual([]);
		expect(removeChip(s, 'q').q).toBe('');
	});
	it('Ryd alle keeps sorting only', () => {
		const s = clearAll({ ...emptyState(), quick: 1, q: 'x', runStatus: ['failed'], orderBy: 'meta.cpr', dir: 'desc', page: 3 });
		expect(s).toEqual({ ...emptyState(), orderBy: 'meta.cpr', dir: 'desc' });
	});
});

import { cellKind, fmtDate, fmtDateTime, progressDots, runChip, runLabel, runWaitText, stepKind, stepLabel } from './status';

describe('Forløb dots', () => {
	it('marks done, current and pending steps', () => {
		expect(progressDots({ index: 2, total: 4, status: 'running' }, 'running')).toEqual(['success', 'running', 'pending', 'pending']);
		expect(progressDots({ index: 4, total: 4, status: 'success' }, 'completed')).toEqual(['success', 'success', 'success', 'success']);
		expect(progressDots(null, 'running')).toEqual([]);
		expect(stepKind('completed')).toBe('success');
	});
});

describe('outcome', () => {
	const rejected = { label: 'Afvist', kind: 'negative' };
	it('shows a negative outcome on a completed step as rejected', () => {
		expect(cellKind({ status: 'completed', outcome: rejected })).toBe('rejected');
		expect(cellKind({ status: 'completed', outcome: { label: 'Godkendt', kind: 'positive' } })).toBe('success');
		expect(cellKind({ status: 'failed', outcome: rejected })).toBe('failed');
		expect(stepLabel({ status: 'completed', outcome: rejected })).toBe('Afvist');
		expect(stepLabel({ status: 'completed' })).toBe('Gennemført');
	});
	it('shows Afvist only for a completed run', () => {
		expect(runLabel({ status: 'completed', outcome: rejected })).toBe('Afvist');
		expect(runLabel({ status: 'completed', outcome: { label: 'Godkendt', kind: 'positive' } })).toBe('Gennemført');
		expect(runLabel({ status: 'running', outcome: rejected })).toBe('Kører');
	});
});

describe('fmtDateTime', () => {
	it('reads a time without zone as UTC and shows Danish time', () => {
		expect(fmtDateTime('2026-12-16T14:43:00')).toBe(fmtDateTime('2026-12-16T15:43:00+01:00'));
		expect(fmtDateTime('2026-12-16T14:43:00')).toContain('15.43');
		expect(fmtDateTime('2026-07-01T10:00:00Z')).toContain('12.00');
		expect(fmtDateTime(null)).toBe('–');
	});
});


describe('deadlines and run status', () => {
	it('shows a waiting step past its deadline as overdue', () => {
		expect(cellKind({ status: 'action_required', overdue: true })).toBe('overdue');
		expect(cellKind({ status: 'action_required', overdue: false })).toBe('action_required');
		expect(stepLabel({ status: 'action_required', overdue: true })).toBe('Tidsfrist overskredet');
		expect(stepLabel({ status: 'action_required' })).toBe('I gang');
		expect(cellKind({ status: 'completed', overdue: true })).toBe('success');
	});
	it('gives the run a status and what it waits for', () => {
		const current = { index: 1, total: 2, name: 'Skoleleder', status: 'action_required' };
		expect(runChip({ status: 'running', overdue: false, current_step: current })).toEqual({ kind: 'action_required', label: 'I gang' });
		expect(runChip({ status: 'running', overdue: true, current_step: current }).label).toBe('Tidsfrist overskredet');
		expect(runChip({ status: 'completed', outcome: { label: 'Afvist', kind: 'negative' } })).toEqual({ kind: 'rejected', label: 'Afvist' });
		expect(runWaitText({ status: 'running', current_step: current })).toBe('Afventer Skoleleder');
		expect(runWaitText({ status: 'failed', current_step: { ...current, status: 'failed' } })).toBe('Fejlet hos Skoleleder');
		expect(runWaitText({ status: 'completed' })).toBe('Gennemført');
	});
	it('formats a deadline as a Danish date', () => {
		expect(fmtDate('2026-12-24')).toBe('24.12.2026');
		expect(fmtDate(null)).toBe('–');
	});
});
