/** Small helpers shared by the schema engine. Semantics follow @rjsf/utils 6.5 where noted. */

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Json = any;
export type Schema = Record<string, Json>;
export type UiSchema = Record<string, Json>;
export interface ErrorSchema {
	__errors?: string[];
	[key: string]: ErrorSchema | string[] | undefined;
}

/** RJSF `isObject`: a plain object (not array, not Date, not File/Blob, not null). */
export function isObject(v: unknown): v is Record<string, Json> {
	if (typeof v !== 'object' || v === null) return false;
	if (Array.isArray(v)) return false;
	if (typeof File !== 'undefined' && v instanceof File) return false;
	if (typeof Date !== 'undefined' && v instanceof Date) return false;
	if (typeof Blob !== 'undefined' && v instanceof Blob) return false;
	return true;
}

/** lodash `isEmpty` for the values that occur in formData. */
export function isEmpty(v: unknown): boolean {
	if (v == null) return true;
	if (Array.isArray(v) || typeof v === 'string') return v.length === 0;
	if (typeof v === 'object') return Object.keys(v as object).length === 0;
	return true; // numbers and booleans are "empty" to lodash
}

export function deepEqual(a: unknown, b: unknown): boolean {
	if (a === b) return true;
	if (typeof a !== typeof b || a === null || b === null || typeof a !== 'object') {
		return Number.isNaN(a) && Number.isNaN(b);
	}
	if (Array.isArray(a) !== Array.isArray(b)) return false;
	if (Array.isArray(a)) {
		const bb = b as unknown[];
		return a.length === bb.length && a.every((x, i) => deepEqual(x, bb[i]));
	}
	const ka = Object.keys(a as object);
	const kb = Object.keys(b as object);
	if (ka.length !== kb.length) return false;
	return ka.every((k) => Object.prototype.hasOwnProperty.call(b, k) && deepEqual((a as Json)[k], (b as Json)[k]));
}

export function clone<T>(v: T): T {
	if (v === undefined) return v;
	return JSON.parse(JSON.stringify(v, (_k, val) => (val === undefined ? null : val)), (_k, val) => val) as T;
}

/** Deep clone that keeps `undefined` values in objects (structuredClone semantics for JSON-ish data). */
export function cloneKeepUndefined<T>(v: T): T {
	if (Array.isArray(v)) return v.map((x) => cloneKeepUndefined(x)) as T;
	if (isObject(v)) {
		const out: Record<string, Json> = {};
		for (const k of Object.keys(v)) out[k] = cloneKeepUndefined(v[k]);
		return out as T;
	}
	return v;
}

/** RJSF `guessType`. */
export function guessType(value: unknown): string {
	if (Array.isArray(value)) return 'array';
	if (typeof value === 'string') return 'string';
	if (value == null) return 'null';
	if (typeof value === 'boolean') return 'boolean';
	if (!isNaN(value as number)) return 'number';
	if (typeof value === 'object') return 'object';
	return 'string';
}

/** RJSF `getSchemaType`. */
export function getSchemaType(schema: Schema): string | string[] | undefined {
	let { type } = schema;
	if (!type && schema.const) return guessType(schema.const);
	if (!type && schema.enum) return 'string';
	if (!type && (schema.properties || schema.additionalProperties)) return 'object';
	if (Array.isArray(type)) {
		if (type.length === 2 && type.includes('null')) type = type.find((t: string) => t !== 'null');
		else type = type[0];
	}
	return type;
}

/** RJSF `mergeSchemas`. */
export function mergeSchemas(obj1: Schema, obj2: Schema): Schema {
	const acc: Schema = Object.assign({}, obj1);
	for (const key of Object.keys(obj2)) {
		const left = obj1 ? obj1[key] : {};
		const right = obj2[key];
		if (obj1 && key in obj1 && isObject(right)) {
			acc[key] = mergeSchemas(left, right);
		} else if (
			obj1 &&
			obj2 &&
			(getSchemaType(obj1) === 'object' || getSchemaType(obj2) === 'object') &&
			key === 'required' &&
			Array.isArray(left) &&
			Array.isArray(right)
		) {
			acc[key] = Array.from(new Set([...left, ...right]));
		} else {
			acc[key] = right;
		}
	}
	return acc;
}

/** RJSF `mergeObjects` (concatArrays = false). */
export function mergeObjects(obj1: Json, obj2: Json): Json {
	return Object.keys(obj2).reduce(
		(acc, key) => {
			const left = obj1 ? obj1[key] : {};
			const right = obj2[key];
			if (obj1 && key in obj1 && isObject(right)) acc[key] = mergeObjects(left, right);
			else acc[key] = right;
			return acc;
		},
		Object.assign({}, obj1)
	);
}

/** lodash `get` with an array path. */
export function getIn(obj: Json, path: (string | number)[]): Json {
	let cur = obj;
	for (const k of path) {
		if (cur == null) return undefined;
		cur = cur[k];
	}
	return cur;
}

/** lodash `hasIn`. */
export function hasIn(obj: Json, path: (string | number)[]): boolean {
	let cur = obj;
	for (const k of path) {
		if (cur == null || typeof cur !== 'object' || !(k in cur)) return false;
		cur = cur[k];
	}
	return true;
}

const isIndex = (k: string | number) => /^(?:0|[1-9]\d*)$/.test(String(k));

/** lodash `set` with an array path (creates arrays for index keys). */
export function setIn(obj: Json, path: (string | number)[], value: Json): Json {
	let cur = obj;
	path.forEach((k, i) => {
		if (i === path.length - 1) {
			cur[k] = value;
			return;
		}
		if (cur[k] == null || typeof cur[k] !== 'object') cur[k] = isIndex(path[i + 1]) ? [] : {};
		cur = cur[k];
	});
	return obj;
}

/** Immutable set: returns a copy of `obj` with `value` at `path` (shallow copies along the path). */
export function assocIn(obj: Json, path: (string | number)[], value: Json): Json {
	if (path.length === 0) return value;
	const [head, ...rest] = path;
	const base = Array.isArray(obj) ? [...obj] : isObject(obj) ? { ...obj } : isIndex(head) ? [] : {};
	(base as Json)[head] = assocIn((base as Json)[head], rest, value);
	return base;
}
