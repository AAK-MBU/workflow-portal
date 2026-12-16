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

export const STEP_LABELS: Record<string, string> = {
	success: 'Gennemført',
	failed: 'Fejlet',
	action_required: 'Kræver handling',
	running: 'Kører',
	pending: 'Afventer',
	skipped: 'Annulleret/sprunget over'
};

export const STEP_BG: Record<string, string> = {
	success: 'bg-green-700',
	failed: 'bg-rose-700',
	action_required: 'bg-orange-600',
	running: 'bg-blue-700',
	pending: 'bg-neutral-400 dark:bg-neutral-700',
	skipped: 'bg-neutral-300 dark:bg-neutral-800'
};

export const STEP_BORDER: Record<string, string> = {
	success: 'border-green-700',
	failed: 'border-rose-700',
	action_required: 'border-orange-600',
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

export const TONE_DOT: Record<string, string> = {
	failed: 'bg-rose-700',
	action_required: 'bg-orange-600',
	success: 'bg-green-700',
	neutral: 'bg-neutral-500'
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

export function fmtDateTime(iso: string | null | undefined): string {
	if (!iso) return '–';
	const d = new Date(iso);
	if (Number.isNaN(d.getTime())) return '–';
	return d.toLocaleString('da-DK', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}
