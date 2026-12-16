import { BffError } from '$lib/api';
import type { ErrorSchema } from '$lib/forms';

/** The field errors of a rejected start form (422 from the BFF), else null. */
export function startFormErrors(e: unknown): ErrorSchema | null {
	if (!(e instanceof BffError) || e.status !== 422) return null;
	const errors = (e.body as { extraErrors?: unknown } | null)?.extraErrors;
	return errors && typeof errors === 'object' && !Array.isArray(errors) ? (errors as ErrorSchema) : null;
}
