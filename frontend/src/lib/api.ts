/**
 * Browser-side calls to the BFF. Every call checks response.ok (R5): a
 * non-2xx answer becomes a BffError that the caller shows in an ErrorBanner.
 */

export class BffError extends Error {
	constructor(
		public status: number,
		public body: unknown
	) {
		super(`BFF answered ${status}`);
	}
}

export async function bffJson<T>(url: string, init: RequestInit = {}): Promise<T> {
	let response: Response;
	try {
		response = await fetch(url, {
			credentials: 'same-origin',
			...init,
			headers: { accept: 'application/json', ...(init.body ? { 'content-type': 'application/json' } : {}), ...init.headers }
		});
	} catch (e) {
		throw new BffError(0, String(e));
	}
	let body: unknown = null;
	try {
		body = await response.json();
	} catch {
		body = null;
	}
	if (response.status === 401 && typeof window !== 'undefined') {
		window.location.href = '/login';
	}
	if (!response.ok) throw new BffError(response.status, body);
	return body as T;
}

export function postJson<T>(url: string, body: unknown, init: RequestInit = {}): Promise<T> {
	return bffJson<T>(url, { method: 'POST', body: JSON.stringify(body ?? {}), ...init });
}

/** A short Danish message for an error from bffJson. */
export function errorMessage(e: unknown, fallback = 'Der opstod en fejl under hentning af data.'): string {
	if (e instanceof BffError) {
		if (e.status === 400) return 'Forespørgslen blev afvist. Det sidst gyldige resultat vises.';
		if (e.status === 403) return 'Du har ikke adgang til denne handling.';
		if (e.status === 404) return 'Det blev ikke fundet, eller du har ikke adgang.';
		if (e.status === 0) return 'Ingen forbindelse. Prøv igen.';
	}
	return fallback;
}
