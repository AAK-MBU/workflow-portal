import { redirect } from '@sveltejs/kit';

// The front page is "Min side": the first overview the user can see. The query string goes along,
// so a link to a run (/?run=<id>, e.g. from Spiff's messages) opens it there.
export const load = async ({ parent, url }) => {
	const { groups } = await parent();
	for (const group of groups) {
		const overview = group.overviews?.[0];
		if (overview) redirect(307, `/group/${group.id}/overview/${overview.id}${url.search}`);
	}
	return {};
};
