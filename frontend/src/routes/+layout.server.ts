import { bffGet } from '$lib/bff';
import type { GroupRef, Me } from '$lib/types';

export const load = async ({ fetch }) => {
	const [me, groups] = await Promise.all([
		bffGet<Me>(fetch, '/bff/me'),
		bffGet<{ groups: GroupRef[] }>(fetch, '/bff/groups')
	]);
	return { me, groups: groups.groups };
};
