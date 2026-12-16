import { describe, expect, it } from 'vitest';
import { BffError } from '$lib/api';
import { applyDefaults, toSubmitData } from '$lib/forms';
import { startFormErrors } from './start';

describe('start form', () => {
	it('reads field errors from a 422 only', () => {
		const extraErrors = { skoleleder: { __errors: ['Feltet skal udfyldes.'] } };
		expect(startFormErrors(new BffError(422, { extraErrors }))).toEqual(extraErrors);
		expect(startFormErrors(new BffError(422, { detail: [] }))).toBeNull();
		expect(startFormErrors(new BffError(502, { extraErrors }))).toBeNull();
		expect(startFormErrors(new Error('x'))).toBeNull();
	});

	it('sends the value of a read-only field fixed by the model', () => {
		const schema = {
			type: 'object',
			properties: {
				puf_gruppe: { type: 'string', readOnly: true, default: '9001', oneOf: [{ const: '9001', title: 'PUF' }] }
			}
		};
		expect(toSubmitData(schema, {}, applyDefaults(schema, {}))).toEqual({ puf_gruppe: '9001' });
	});
});
