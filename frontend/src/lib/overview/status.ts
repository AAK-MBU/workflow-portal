/** Step and run status: colours and Danish labels. API step status may be
 * "success" (v1 name) or "completed"; both mean done. */

export function stepKind(status: string | null | undefined): string {
	switch (status) {
		case 'success':
		case 'completed':
			return 'success';
		case 'failed':
			return 'failed';
		case 'action_required':
			return 'action_required';
		case 'running':
			return 'running';
		case 'skipped':
		case 'cancelled':
			return 'skipped';
		default:
			return 'pending';
	}
}

type HasOutcome = {
	status: string | null | undefined;
	outcome?: { label?: string; kind?: string } | null;
	overdue?: boolean | null;
};

/** A completed step whose outcome is negative (e.g. Afvist) shows as rejected, not as done. */
export function cellKind(step: HasOutcome): string {
	const kind = stepKind(step.status);
	if (kind === 'success' && step.outcome?.kind === 'negative') return 'rejected';
	if ((kind === 'action_required' || kind === 'running') && step.overdue) return 'overdue';
	return kind;
}

export const STEP_LABELS: Record<string, string> = {
	success: 'Gennemført',
	rejected: 'Afvist',
	failed: 'Fejlet',
	action_required: 'I gang',
	overdue: 'Tidsfrist overskredet',
	running: 'Kører',
	pending: 'Afventer',
	skipped: 'Annulleret/sprunget over'
};

export const STEP_BG: Record<string, string> = {
	success: 'bg-green-700',
	rejected: 'bg-rose-700',
	failed: 'bg-rose-700',
	action_required: 'bg-blue-700',
	overdue: 'bg-orange-600',
	running: 'bg-blue-700',
	pending: 'bg-neutral-400 dark:bg-neutral-700',
	skipped: 'bg-neutral-300 dark:bg-neutral-800'
};

export const STEP_BORDER: Record<string, string> = {
	success: 'border-green-700',
	rejected: 'border-rose-700',
	failed: 'border-rose-700',
	action_required: 'border-blue-700',
	overdue: 'border-orange-600',
	running: 'border-blue-700',
	pending: 'border-neutral-400',
	skipped: 'border-neutral-300'
};

export const RUN_LABELS: Record<string, string> = {
	pending: 'Afventer',
	running: 'Kører',
	completed: 'Gennemført',
	failed: 'Fejlet',
	cancelled: 'Annulleret'
};

/** The step's label: its outcome (Godkendt, Afvist …) when it has one, else its status. */
export function stepLabel(step: HasOutcome): string {
	return step.outcome?.label || STEP_LABELS[cellKind(step)];
}

/** The run's label: a completed run with a negative outcome shows it (Afvist), else its status. */
export function runLabel(run: { status: string; outcome?: { label?: string; kind?: string } | null }): string {
	if (run.status === 'completed' && run.outcome?.kind === 'negative' && run.outcome.label) return run.outcome.label;
	return RUN_LABELS[run.status] ?? run.status;
}

type RunLike = {
	status: string;
	overdue?: boolean | null;
	outcome?: { label?: string; kind?: string } | null;
	current_step?: { name?: string | null; status?: string } | null;
};

/** The run's status as in the overview: Gennemført/Afvist, Fejlet, Tidsfrist overskredet or I gang. */
export function runChip(run: RunLike): { kind: string; label: string } {
	if (run.status === 'completed') return { kind: run.outcome?.kind === 'negative' ? 'rejected' : 'success', label: runLabel(run) };
	if (run.status === 'failed') return { kind: 'failed', label: 'Fejlet' };
	if (run.status === 'cancelled') return { kind: 'skipped', label: 'Annulleret' };
	if (run.overdue) return { kind: 'overdue', label: 'Tidsfrist overskredet' };
	return { kind: 'action_required', label: 'I gang' };
}

/** What the run waits for, from its current step: "Afventer Skoleleder", "Fejlet hos PUF" … */
export function runWaitText(run: RunLike): string {
	if (run.status === 'completed') return runLabel(run);
	const name = run.current_step?.name;
	if (!name) return RUN_LABELS[run.status] ?? run.status;
	if (run.current_step?.status === 'failed') return `Fejlet hos ${name}`;
	return `Afventer ${name}`;
}

/** A date (YYYY-MM-DD) as dd.mm.yyyy; deadlines have no time. */
export function fmtDate(value: string | null | undefined): string {
	const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(value ?? '');
	return m ? `${m[3]}.${m[2]}.${m[1]}` : '–';
}

export const TONE_DOT: Record<string, string> = {
	failed: 'bg-rose-700',
	action_required: 'bg-orange-600',
	success: 'bg-green-700',
	neutral: 'bg-neutral-500',
	ongoing: 'bg-blue-600',
	overdue: 'bg-orange-500',
	mine: 'bg-violet-500'
};

export const SORT_FIELD_LABELS: Record<string, string> = {
	status: 'Status',
	started_at: 'Starttidspunkt',
	finished_at: 'Sluttidspunkt'
};

/** Progress dots for the Forløb column from current_step {index (1-based), total, status}. */
export function progressDots(current: { index: number; total: number; status: string } | null, runStatus: string): string[] {
	if (!current || !current.total) return [];
	const idx = Math.max(1, Math.min(current.index, current.total));
	return Array.from({ length: current.total }, (_, i) => {
		if (runStatus === 'completed') return 'success';
		if (i + 1 < idx) return 'success';
		if (i + 1 === idx) return stepKind(current.status);
		return 'pending';
	});
}

/** Danish time. The API sends UTC, often without a zone (``2026-12-16T14:43:00``), so a
 * time without one is read as UTC, the same on the server and in the browser. */
export function fmtDateTime(iso: string | null | undefined): string {
	if (!iso) return '–';
	const utc = /[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`;
	const d = new Date(utc);
	if (Number.isNaN(d.getTime())) return '–';
	return d.toLocaleString('da-DK', { timeZone: 'Europe/Copenhagen', day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}
