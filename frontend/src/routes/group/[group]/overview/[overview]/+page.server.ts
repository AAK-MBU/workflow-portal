import { bffGet } from '$lib/bff';
import type { OverviewConfig } from '$lib/types';

export const load = async ({ fetch, params, url }) => ({
	config: await bffGet<OverviewConfig>(
		fetch,
		`/bff/group/${encodeURIComponent(params.group)}/overview/${encodeURIComponent(params.overview)}`
	),
	search: url.search
});
