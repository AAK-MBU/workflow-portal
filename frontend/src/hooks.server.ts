/**
 * Server-side fetch hook. Load functions fetch '/bff/...' relative to the
 * public origin; here those calls go to the BFF container on the internal
 * network with the browser's cookie, and the BFF's Set-Cookie is mirrored
 * back to the browser. Nothing else is forwarded.
 */
import { env } from '$env/dynamic/private';
import type { Cookies, HandleFetch } from '@sveltejs/kit';

const BACKEND_URL = env.BACKEND_URL?.replace(/\/+$/, '') || '';

export const handleFetch: HandleFetch = async ({ event, request, fetch }) => {
	if (!BACKEND_URL) return fetch(request);
	const url = new URL(request.url);
	if (url.origin !== event.url.origin || !url.pathname.startsWith('/bff/')) {
		return fetch(request);
	}
	const headers = new Headers({ accept: request.headers.get('accept') ?? 'application/json' });
	const contentType = request.headers.get('content-type');
	if (contentType) headers.set('content-type', contentType);
	const cookie = event.request.headers.get('cookie');
	if (cookie) headers.set('cookie', cookie);
	const body = request.method === 'GET' || request.method === 'HEAD' ? undefined : await request.arrayBuffer();
	const response = await fetch(`${BACKEND_URL}${url.pathname}${url.search}`, {
		method: request.method,
		headers,
		body,
		redirect: 'manual'
	});
	mirrorCookies(response, event.cookies);
	return response;
};

export function mirrorCookies(response: Response, cookies: Cookies): void {
	for (const raw of response.headers.getSetCookie()) {
		const [pair, ...attrs] = raw.split(';');
		const i = pair.indexOf('=');
		if (i < 0) continue;
		const name = pair.slice(0, i).trim();
		const value = pair.slice(i + 1).trim();
		// encode must be identity: Starlette's cookie is base64 + signature.
		const opts: Parameters<Cookies['set']>[2] = { path: '/', encode: (v: string) => v };
		let expired = false;
		for (const a of attrs) {
			const [k, ...rest] = a.split('=');
			const key = k.trim().toLowerCase();
			const v = rest.join('=').trim();
			if (key === 'path' && v) opts.path = v;
			else if (key === 'max-age' && v) {
				opts.maxAge = Number(v);
				if (Number(v) <= 0) expired = true;
			} else if (key === 'expires' && v && new Date(v).getTime() <= Date.now()) expired = true;
			else if (key === 'httponly') opts.httpOnly = true;
			else if (key === 'secure') opts.secure = true;
			else if (key === 'samesite') opts.sameSite = v.toLowerCase() as 'lax' | 'strict' | 'none';
		}
		if (expired) cookies.delete(name, { path: opts.path ?? '/' });
		else cookies.set(name, value, opts);
	}
}
