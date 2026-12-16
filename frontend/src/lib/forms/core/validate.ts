/**
 * Minimal JSON Schema `isValid` used ONLY to resolve conditions (dependencies/oneOf branches, if/then/else,
 * oneOf option matching) the same way RJSF does with Ajv. It is not a form validator: the API validates (K5.4).
 * Supported keywords: type, const, enum, required, properties, items, additionalItems (ignored), minItems,
 * maxItems, uniqueItems, contains, minimum, maximum, exclusiveMinimum, exclusiveMaximum, multipleOf,
 * minLength, maxLength, pattern, not, allOf, anyOf, oneOf, if/then/else, dependencies, minProperties,
 * maxProperties. Unknown keywords (format, $ref, ...) are treated as satisfied.
 */
import { deepEqual, isObject, type Json, type Schema } from './utils';

function typeOk(type: string, v: Json): boolean {
	switch (type) {
		case 'null':
			return v === null;
		case 'boolean':
			return typeof v === 'boolean';
		case 'string':
			return typeof v === 'string';
		case 'number':
			return typeof v === 'number' && Number.isFinite(v);
		case 'integer':
			return typeof v === 'number' && Number.isInteger(v);
		case 'array':
			return Array.isArray(v);
		case 'object':
			return typeof v === 'object' && v !== null && !Array.isArray(v);
		default:
			return true;
	}
}

export function isValid(schema: Json, data: Json): boolean {
	if (schema === true || schema === undefined) return true;
	if (schema === false) return false;
	if (!isObject(schema)) return true;
	const s = schema as Schema;

	if (s.type !== undefined) {
		const types: string[] = Array.isArray(s.type) ? s.type : [s.type];
		if (!types.some((t) => typeOk(t, data))) return false;
	}
	if ('const' in s && !deepEqual(s.const, data)) return false;
	if (Array.isArray(s.enum) && !s.enum.some((e: Json) => deepEqual(e, data))) return false;

	if (typeof data === 'number') {
		if (typeof s.minimum === 'number' && data < s.minimum) return false;
		if (typeof s.maximum === 'number' && data > s.maximum) return false;
		if (typeof s.exclusiveMinimum === 'number' && data <= s.exclusiveMinimum) return false;
		if (typeof s.exclusiveMaximum === 'number' && data >= s.exclusiveMaximum) return false;
		if (typeof s.multipleOf === 'number' && s.multipleOf > 0) {
			const q = data / s.multipleOf;
			if (Math.abs(q - Math.round(q)) > 1e-9) return false;
		}
	}
	if (typeof data === 'string') {
		const len = [...data].length;
		if (typeof s.minLength === 'number' && len < s.minLength) return false;
		if (typeof s.maxLength === 'number' && len > s.maxLength) return false;
		if (typeof s.pattern === 'string') {
			try {
				if (!new RegExp(s.pattern, 'u').test(data)) return false;
			} catch {
				/* invalid pattern: ignore */
			}
		}
	}
	if (Array.isArray(data)) {
		if (typeof s.minItems === 'number' && data.length < s.minItems) return false;
		if (typeof s.maxItems === 'number' && data.length > s.maxItems) return false;
		if (s.uniqueItems === true) {
			for (let i = 0; i < data.length; i++)
				for (let j = i + 1; j < data.length; j++) if (deepEqual(data[i], data[j])) return false;
		}
		if (Array.isArray(s.items)) {
			if (!s.items.every((it: Json, i: number) => i >= data.length || isValid(it, data[i]))) return false;
		} else if (s.items !== undefined) {
			if (!data.every((x) => isValid(s.items, x))) return false;
		}
		if (s.contains !== undefined && !data.some((x) => isValid(s.contains, x))) return false;
	}
	if (isObject(data)) {
		if (Array.isArray(s.required) && !s.required.every((k: string) => k in data && data[k] !== undefined))
			return false;
		const n = Object.keys(data).filter((k) => data[k] !== undefined).length;
		if (typeof s.minProperties === 'number' && n < s.minProperties) return false;
		if (typeof s.maxProperties === 'number' && n > s.maxProperties) return false;
		if (isObject(s.properties)) {
			for (const [k, sub] of Object.entries(s.properties)) {
				if (k in data && data[k] !== undefined && !isValid(sub, data[k])) return false;
			}
		}
		if (isObject(s.dependencies)) {
			for (const [k, dep] of Object.entries(s.dependencies)) {
				if (!(k in data) || data[k] === undefined) continue;
				if (Array.isArray(dep)) {
					if (!dep.every((r: string) => r in data && data[r] !== undefined)) return false;
				} else if (!isValid(dep, data)) return false;
			}
		}
	}
	if (Array.isArray(s.allOf) && !s.allOf.every((x: Json) => isValid(x, data))) return false;
	if (Array.isArray(s.anyOf) && !s.anyOf.some((x: Json) => isValid(x, data))) return false;
	if (Array.isArray(s.oneOf) && s.oneOf.filter((x: Json) => isValid(x, data)).length !== 1) return false;
	if (s.not !== undefined && isValid(s.not, data)) return false;
	if (s.if !== undefined) {
		if (isValid(s.if, data)) {
			if (s.then !== undefined && !isValid(s.then, data)) return false;
		} else if (s.else !== undefined && !isValid(s.else, data)) return false;
	}
	return true;
}
