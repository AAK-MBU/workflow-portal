/**
 * B.4.5: the formData that leaves the form. RJSF `omitExtraData` (+ `liveOmit`) on top of the value rules that
 * RJSF's widgets apply while the user types: "" is never a value, display-only fields (type null) are null,
 * and an unknown input has no value (K5.8). `ui:widget: hidden` still sends its value.
 */
import { getDefaultFormState, type DefaultsBehavior } from './defaults';
import { omitExtraData } from './omit';
import { retrieveSchema } from './retrieve';
import { fieldInfo, orderProperties } from './ui';
import { isObject, type Json, type Schema, type UiSchema } from './utils';

/** Removes `undefined` (and "" when `dropEmptyStrings`) recursively; keeps array positions. */
function clean(v: Json, dropEmptyStrings: boolean): Json {
	if (Array.isArray(v)) return v.map((x) => (x === undefined ? null : clean(x, dropEmptyStrings)));
	if (isObject(v)) {
		const out: Record<string, Json> = {};
		for (const [k, x] of Object.entries(v)) {
			if (x === undefined) continue;
			if (dropEmptyStrings && x === '') continue;
			out[k] = clean(x, dropEmptyStrings);
		}
		return out;
	}
	return v;
}

export interface WalkedField {
	path: string[];
	schema: Schema;
	ui: UiSchema;
	required: boolean;
	display: ReturnType<typeof fieldInfo>['display'];
}

/** Visits every visible field (after dependencies/if-then-else are resolved against formData). */
export function walkFields(
	schema: Schema,
	uiSchema: UiSchema,
	formData: Json,
	visit: (f: WalkedField) => void,
	path: string[] = []
): void {
	const resolved = retrieveSchema(schema, formData);
	const props = isObject(resolved.properties) ? resolved.properties : {};
	const required: string[] = Array.isArray(resolved.required) ? resolved.required : [];
	for (const name of orderProperties(Object.keys(props), uiSchema?.['ui:order'])) {
		const sub = props[name];
		if (!isObject(sub)) continue;
		const ui = isObject(uiSchema?.[name]) ? uiSchema[name] : {};
		const value = isObject(formData) ? formData[name] : undefined;
		const subResolved = retrieveSchema(sub, value);
		const { display } = fieldInfo(subResolved, ui);
		const f: WalkedField = { path: [...path, name], schema: subResolved, ui, required: required.includes(name), display };
		visit(f);
		if (display === 'group') walkFields(subResolved, ui, value, visit, f.path);
		if (display === 'array_objects' && Array.isArray(value) && isObject(subResolved.items)) {
			value.forEach((item, i) =>
				walkFields(subResolved.items, isObject(ui.items) ? ui.items : {}, item, visit, [...f.path, String(i)])
			);
		}
	}
}

function setNullFields(schema: Schema, uiSchema: UiSchema, formData: Json): Json {
	const resolved = retrieveSchema(schema, formData);
	if (!isObject(resolved.properties)) return formData;
	const out: Record<string, Json> = isObject(formData) ? { ...formData } : {};
	for (const [name, sub] of Object.entries(resolved.properties as Record<string, Json>)) {
		if (!isObject(sub)) continue;
		const ui = isObject(uiSchema?.[name]) ? uiSchema[name] : {};
		const subResolved = retrieveSchema(sub, out[name]);
		const { display } = fieldInfo(subResolved, ui);
		if (display === 'text' && out[name] === undefined) out[name] = null;
		else if (display === 'group' && isObject(out[name])) out[name] = setNullFields(subResolved, ui, out[name]);
		else if (display === 'array_objects' && Array.isArray(out[name]) && isObject(subResolved.items)) {
			out[name] = out[name].map((item: Json) =>
				isObject(item) ? setNullFields(subResolved.items, isObject(ui.items) ? ui.items : {}, item) : item
			);
		}
	}
	return out;
}

/** RJSF's NullField sets `null` for every rendered `type: "null"` field. */
export function fillNullFields(schema: Schema, uiSchema: UiSchema, formData: Json): Json {
	if (!isObject(formData) && formData !== undefined) return formData;
	return setNullFields(schema, uiSchema ?? {}, formData ?? {});
}

function dropUnknown(schema: Schema, uiSchema: UiSchema, formData: Json): Json {
	if (!isObject(formData)) return formData;
	const out: Record<string, Json> = { ...formData };
	walkFields(schema, uiSchema, formData, (f) => {
		if (f.display !== 'unknown') return;
		let parent: Json = out;
		const p = f.path;
		for (let i = 0; i < p.length - 1; i++) {
			const k = p[i];
			if (parent[k] == null || typeof parent[k] !== 'object') return;
			parent[k] = Array.isArray(parent[k]) ? [...parent[k]] : { ...parent[k] };
			parent = parent[k];
		}
		delete parent[p[p.length - 1]];
	});
	return out;
}

/**
 * The formData to send in `{ ref, formData }`: "" removed, null for display fields, unknown inputs removed,
 * then RJSF `omitExtraData` (fields outside the schema and fields hidden by a condition are removed).
 */
export function toSubmitData(schema: Schema, uiSchema: UiSchema = {}, formData: Json = {}): Json {
	let data = clean(formData ?? {}, true);
	data = fillNullFields(schema, uiSchema ?? {}, data);
	data = dropUnknown(schema, uiSchema ?? {}, data);
	data = omitExtraData(schema, data);
	return clean(data, true) ?? {};
}

/** RJSF defaults on open (`getDefaultFormState`). Existing values are kept. */
export function applyDefaults(schema: Schema, formData: Json = {}, behavior?: DefaultsBehavior): Json {
	return getDefaultFormState(schema, formData ?? {}, behavior) ?? {};
}

/** Paths ("vaerge.navn") of visible required fields that cannot be shown (K5.8). */
export function unknownRequiredFields(schema: Schema, uiSchema: UiSchema = {}, formData: Json = {}): string[] {
	const out: string[] = [];
	walkFields(schema, uiSchema ?? {}, formData ?? {}, (f) => {
		if (f.display === 'unknown' && f.required && !f.schema.readOnly) out.push(f.path.join('.'));
	});
	return out;
}
