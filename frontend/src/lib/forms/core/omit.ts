/**
 * Port of @rjsf/utils 6.5 `omitExtraData` (toPathSchema + getFieldNames + lodash pick): returns formData with
 * every value that is not described by the (condition-resolved) schema removed.
 */
import { getClosestMatchingOption, retrieveSchema } from './retrieve';
import { cloneKeepUndefined, deepEqual, getIn, hasIn, isEmpty, isObject, setIn, type Json, type Schema } from './utils';

const NAME = '$name';
type PathSchema = { [NAME]: string; [k: string]: Json };

function toPathSchemaInternal(schema: Schema, name: string, formData: Json, recurse: Schema[]): PathSchema {
	if ('$ref' in schema || 'dependencies' in schema || 'allOf' in schema || 'if' in schema) {
		const s = retrieveSchema(schema, formData);
		if (!recurse.some((r) => deepEqual(r, s))) {
			return toPathSchemaInternal(s, name, formData, recurse.concat([s]));
		}
	}
	let pathSchema: PathSchema = { [NAME]: name.replace(/^\./, '') };
	if ('oneOf' in schema || 'anyOf' in schema) {
		const xxxOf: Schema[] = 'oneOf' in schema ? schema.oneOf : schema.anyOf;
		const index = getClosestMatchingOption(formData, xxxOf, 0);
		const sub = xxxOf[index];
		if (isObject(sub)) pathSchema = { ...pathSchema, ...toPathSchemaInternal(sub, name, formData, recurse) };
	}
	if ('additionalProperties' in schema && schema.additionalProperties !== false) {
		pathSchema.__rjsf_additionalProperties = true;
		const additional = isObject(schema.additionalProperties) ? schema.additionalProperties : {};
		const defined = schema.properties ?? {};
		for (const key of Object.keys(formData ?? {})) {
			if (!(key in defined)) {
				pathSchema[key] = toPathSchemaInternal(additional, `${name}.${key}`, getIn(formData, [key]), recurse);
			}
		}
	}
	if ('items' in schema && Array.isArray(formData)) {
		const { items, additionalItems } = schema;
		if (Array.isArray(items)) {
			formData.forEach((el, i) => {
				if (items[i]) pathSchema[i] = toPathSchemaInternal(items[i], `${name}.${i}`, el, recurse);
				else if (additionalItems) pathSchema[i] = toPathSchemaInternal(additionalItems, `${name}.${i}`, el, recurse);
			});
		} else {
			formData.forEach((el, i) => {
				pathSchema[i] = toPathSchemaInternal(isObject(items) ? items : {}, `${name}.${i}`, el, recurse);
			});
		}
	} else if ('properties' in schema) {
		for (const property in schema.properties) {
			const field = getIn(schema, ['properties', property]) ?? {};
			pathSchema[property] = toPathSchemaInternal(
				isObject(field) ? field : {},
				`${name}.${property}`,
				getIn(formData, [property]),
				recurse
			);
		}
	}
	return pathSchema;
}

export function toPathSchema(schema: Schema, formData?: Json): PathSchema {
	return toPathSchemaInternal(schema, '', formData, []);
}

function getFieldNames(pathSchema: PathSchema, formData: Json): string[][] {
	const hasData = (value: Json, isLeaf: boolean) =>
		typeof value !== 'object' || isEmpty(value) || (isLeaf && !isEmpty(value));
	const walk = (obj: Record<string, Json>, acc: string[][] = [], paths: string[][] = [[]]) => {
		const keys = Object.keys(obj);
		for (const key of keys) {
			const data = obj[key];
			if (typeof data === 'object') {
				const newPaths = paths.map((p) => [...p, key]);
				if (data.__rjsf_additionalProperties && data[NAME] !== '') acc.push(data[NAME]);
				else walk(data, acc, newPaths);
			} else if (key === NAME && data !== '') {
				for (const path of paths) {
					const formValue = getIn(formData, path);
					const isLeaf = keys.length === 1;
					if (
						hasData(formValue, isLeaf) ||
						(Array.isArray(formValue) && formValue.every((v) => hasData(v, isLeaf)))
					) {
						acc.push(path);
					}
				}
			}
		}
		return acc;
	};
	return walk(pathSchema);
}

function pick(obj: Json, paths: (string[] | string)[]): Json {
	const out: Record<string, Json> = {};
	for (const p of paths) {
		const path = Array.isArray(p) ? p : String(p).split('.');
		if (hasIn(obj, path)) setIn(out, path, getIn(obj, path));
	}
	return out;
}

/** RJSF `omitExtraData(schema, formData)`. */
export function omitExtraData(schema: Schema, formData: Json): Json {
	const data = cloneKeepUndefined(formData);
	const retrieved = retrieveSchema(schema, data);
	const pathSchema = toPathSchema(retrieved, data);
	const fieldNames = getFieldNames(pathSchema, data);
	if (fieldNames.length === 0 && typeof data !== 'object') return data;
	const picked = pick(data, fieldNames);
	if (Array.isArray(data)) return Object.keys(picked).map((k) => picked[k]);
	return cloneKeepUndefined(picked);
}
