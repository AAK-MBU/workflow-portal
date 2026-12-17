import type { CurrentStep, StepCell, StepColumn, StepOutcome } from '../types';

export type CaseInfo = {
	case_system: string;
	case_id: string;
	case_number: string | null;
	enhed: string | null;
	navn?: string | null;
	run_count?: number;
	latest_status?: string | null;
	latest_run_at?: string | null;
	url?: string;
};

export type CaseRun = {
	id: number;
	process_id: number;
	process_name: string | null;
	entity_name?: string | null;
	status: string;
	started_at: string | null;
	finished_at: string | null;
	created_at: string | null;
	current_step: CurrentStep;
	/** Completed run: the outcome of its latest step with one. */
	outcome?: StepOutcome;
	deadline?: string | null;
	overdue?: boolean;
	access?: { sources: string[] };
	meta?: Record<string, unknown>;
	case_system?: string | null;
	case_id?: string | null;
	/** Case page only: aligned to the group's step columns (null = run lacks that step). */
	steps?: (StepCell | null)[];
};

/** One run with its steps, opened without the case page. */
export type RunView = { run: Omit<CaseRun, 'steps'> & { steps: StepCell[] }; urls: { actions: string } };

export type WorkflowType = { key: string; label: string; process_id: number };

/** The workflow's start form from the model in Spiff; ``schema`` is null without one. */
export type StartForm = { schema: Record<string, unknown> | null; uiSchema: Record<string, unknown> };

export type CasePage = {
	case: CaseInfo;
	groups: {
		process_id: number;
		label: string | null;
		workflow: string | null;
		runs: CaseRun[];
		steps: StepColumn[];
		overview_url: string | null;
	}[];
	workflows: WorkflowType[];
	can_start: boolean;
	can_run: boolean;
	truncated: boolean;
	urls: { self: string; start: string | null; actions: string; page: string };
};

export type MyCases = {
	cases: { items: CaseInfo[]; total: number; page: number; size: number; pages: number };
	assigned: { runs: CaseRun[]; truncated: boolean };
	enheder: string[];
};
