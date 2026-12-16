import { bffGet } from '$lib/bff';
import type { CasePage } from '$lib/cases';

// GET /bff/cases/... makes the API create the case page on the first visit (idempotent PUT).
export const load = async ({ fetch, params }) =>
	bffGet<CasePage>(fetch, `/bff/cases/${encodeURIComponent(params.system)}/${encodeURIComponent(params.case_ref)}`);
