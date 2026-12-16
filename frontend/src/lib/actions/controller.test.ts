import { describe, expect, it } from 'vitest';
import { BffError } from '$lib/api';
import { CONFLICT_FALLBACK, conflictMessage, safeRedirectUrl } from './controller.svelte';

describe('action errors and redirects', () => {
	it('shows the API message on 409, nothing special otherwise', () => {
		expect(conflictMessage(new BffError(409, { error: 'conflict', detail: 'Opgaven er allerede sendt' }))).toBe(
			'Opgaven er allerede sendt'
		);
		expect(conflictMessage(new BffError(409, { error: 'conflict', detail: null }))).toBe(CONFLICT_FALLBACK);
		expect(conflictMessage(new BffError(502, { error: 'upstream' }))).toBeNull();
		expect(conflictMessage(new Error('x'))).toBeNull();
	});
	it('only opens https URLs (K3.8)', () => {
		expect(safeRedirectUrl('https://sbsys.example/sag/1')).toBe('https://sbsys.example/sag/1');
		expect(safeRedirectUrl('http://sbsys.example')).toBeNull();
		expect(safeRedirectUrl('javascript:alert(1)')).toBeNull();
		expect(safeRedirectUrl(42)).toBeNull();
	});
});
