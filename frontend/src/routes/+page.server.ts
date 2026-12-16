import { bffGet } from '$lib/bff';
import type { MyCases } from '$lib/cases';

// Mine sager (front page). Filters in the URL; the search text only in POST bodies (R9).
export const load = async ({ fetch, url }) => {
	const params = new URLSearchParams();
	for (const key of ['enhed', 'run_status', 'page']) {
		const v = url.searchParams.get(key);
		if (v) params.set(key, v);
	}
	const qs = params.toString();
	return { initial: await bffGet<MyCases>(fetch, `/bff/me/cases${qs ? `?${qs}` : ''}`), search: url.search };
};
