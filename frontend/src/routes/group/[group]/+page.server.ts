import { bffGet } from '$lib/bff';
import type { GroupRef } from '$lib/types';

export const load = async ({ fetch, params }) =>
	bffGet<{ group: GroupRef }>(fetch, `/bff/group/${encodeURIComponent(params.group)}`);
