import { error, redirect } from '@sveltejs/kit';

/** GET a BFF JSON route from a load function; 401 -> login, other errors -> error page. */
export async function bffGet<T>(fetch: typeof globalThis.fetch, path: string): Promise<T> {
	let res: Response;
	try {
		res = await fetch(path, { headers: { accept: 'application/json' } });
	} catch {
		error(502, 'BFF kunne ikke nås');
	}
	if (res.status === 401) redirect(302, '/login');
	if (!res.ok) {
		let message = res.statusText || 'Fejl';
		try {
			const body = await res.json();
			if (typeof body?.detail === 'string') message = body.detail;
			else if (body?.error === 'not_found') message = 'Ikke fundet';
			else if (body?.error === 'upstream') message = 'Procesoverblikkets API svarede ikke som forventet';
		} catch {
			/* not JSON */
		}
		error(res.status, message);
	}
	return (await res.json()) as T;
}
