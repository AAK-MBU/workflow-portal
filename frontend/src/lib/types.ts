// Shapes returned by the BFF (bff/app/routes.py, overview.py, cases.py).

export type Action = {
	ref: string;
	label: string;
	style?: 'primary' | 'secondary' | string;
	expects?: 'view' | 'close';
};

export type ActionElement = {
	title?: string | null;
	description?: string | null;
	actions: Action[];
	error?: { type?: string | null; description?: string | null } | null;
};

export type Failure = { code?: string | number | null; message?: string | null; occurred_at?: string | null } | null;

/** What was decided in a step (API v2 ``outcome``); ``details`` are the fields the model shows. */
export type StepOutcome = {
	value: string;
	label: string;
	kind: 'positive' | 'negative' | 'neutral' | string;
	by: string | null;
	at: string | null;
	details: { label: string; value: string }[];
} | null;

export type StepCell = {
	id: number;
	step_id: number;
	step_index: number;
	name: string;
	status: string;
	started_at: string | null;
	finished_at: string | null;
	can_rerun: boolean | null;
	failure: Failure;
	outcome?: StepOutcome;
	due_date?: string | null;
	overdue?: boolean;
	icon: string | null;
	action_element: ActionElement | null;
	rerun_url?: string;
};

export type CurrentStep = { index: number; total: number; name: string; status: string } | null;

export type MetaCell = { value: unknown; raw_value_url?: string };

export type Row = {
	id: number;
	process_id: number;
	process_name: string | null;
	entity_id: string | null;
	entity_name: string | null;
	status: string;
	started_at: string | null;
	finished_at: string | null;
	created_at: string | null;
	case_system: string | null;
	case_id: string | null;
	current_step: CurrentStep;
	step_counts: Record<string, number> | null;
	outcome?: StepOutcome;
	deadline?: string | null;
	overdue?: boolean;
	case_url?: string;
	meta_cells: MetaCell[];
	steps?: (StepCell | null)[];
};

export type ColumnDef = {
	key: string;
	label: string;
	data: string;
	is_copyable: boolean;
	is_sortable: boolean;
	is_masked: boolean;
};

export type StepColumn = { step_id: number; name: string; index: number };

export type DataPage = {
	mode: 'steps' | 'progress';
	columns: { meta: ColumnDef[]; steps: StepColumn[] };
	rows: Row[];
	total: number;
	page: number;
	pages: number;
	size: number;
	locked: boolean;
	order_by: string;
	sort_direction: 'asc' | 'desc';
	process_ids: number[];
};

export type FilterSection =
	| { type: 'status'; title?: string | null; description?: string | null; options: string[] }
	| { type: 'period'; title?: string | null; description?: string | null; fields: ('created' | 'started' | 'finished')[] };

export type DimensionFilter = {
	type: 'process' | 'meta';
	label: string;
	data: string | null;
	searchable: boolean;
	options_from: string;
};

export type GroupRef = { id: number; label: string; overviews: { id: number; label: string; published?: boolean }[] };

export type OverviewConfig = {
	overview: { id: number; label: string; published: boolean };
	group: GroupRef;
	title: string;
	page_size: number;
	columns: ColumnDef[];
	quick_filters: { index: number; label: string; tone: string; sets_run_status: boolean; is_failed: boolean }[];
	preset: string | null;
	default_sort: { order_by: string; sort_direction: 'asc' | 'desc' };
	search: { title: string; minimum_search_query_length: number } | null;
	sort: { step_fields: string[] };
	filter: { title: string; sections: FilterSection[]; failed_at: boolean } | null;
	dimension_filters: DimensionFilter[];
	process_count: number;
	can_run: boolean;
	can_search: boolean;
	locked: boolean;
	urls: { data: string; counts: string; facets: string; actions: string };
};

export type FacetOption = { value: string; label: string; count: number };

export type ViewPayload = {
	title: string;
	subtitle?: string | null;
	schema: Record<string, unknown>;
	uiSchema: Record<string, unknown>;
	formData: Record<string, unknown>;
	extraErrors?: Record<string, unknown> | null;
	actions: Action[];
};

export type ActionResponse =
	| { type: 'view'; view: ViewPayload }
	| { type: 'close'; message?: string | null }
	| { type: 'redirect'; url: string };

export type Me = {
	az_ident: string;
	name: string | null;
	roles: string[];
	is_admin: boolean;
	can_run: boolean;
	can_search: boolean;
	site_title: string;
};
