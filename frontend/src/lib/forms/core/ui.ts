/**
 * B.4.2/B.4.3: uiSchema helpers and the choice of display for a field. Anything outside the contract is
 * `unknown` (K5.7) and renders as title + description.
 */
import { retrieveSchema, isSelect } from './retrieve';
import { isObject, type Json, type Schema, type UiSchema } from './utils';

export type Display =
	| 'text' // type null (display-only)
	| 'group'
	| 'checkbox'
	| 'multi_select'
	| 'number'
	| 'select'
	| 'radio'
	| 'date'
	| 'datetime'
	| 'time'
	| 'textarea'
	| 'text_input'
	| 'hidden'
	| 'array_objects'
	| 'custom' // a ui:widget the host registered (registerWidget)
	| 'unknown';

/** ui:widget values accepted per display. Standard RJSF names are accepted where they mean the same thing. */
const STRING_WIDGETS = new Set(['text', 'textarea', 'email', 'uri', 'url', 'markdown']);
const NUMBER_WIDGETS = new Set(['text', 'updown', 'formattedNumber']);
const DATE_WIDGETS: Record<string, string> = { date: 'date', datetime: 'date-time', 'date-time': 'date-time', time: 'time' };
const SELECT_WIDGETS = new Set(['select', 'radio', 'auto-select-single-option']);

/** RJSF `getUiOptions`: merges `ui:options` with top-level `ui:<key>` entries (the latter win). */
export function uiOptions(ui: UiSchema | undefined): Record<string, Json> {
	if (!isObject(ui)) return {};
	const out: Record<string, Json> = {};
	if (isObject(ui['ui:options'])) Object.assign(out, ui['ui:options']);
	for (const [k, v] of Object.entries(ui)) {
		if (k.startsWith('ui:') && k !== 'ui:options') out[k.slice(3)] = v;
	}
	return out;
}

export interface FieldInfo {
	display: Display;
	/** Why the field is unknown (for debugging / data attributes). */
	reason?: string;
	widget?: string;
}

function hasChoices(s: Json): boolean {
	return isObject(s) && (Array.isArray(s.enum) || isSelect(s));
}

/** Decide how a (condition-resolved) field schema is shown. */
const CUSTOM_WIDGETS = new Set<string>();

/** Lets the host render `ui:widget: <name>` itself (JsonForm's `widgets`). The field then has a value. */
export function registerWidget(name: string): void {
	CUSTOM_WIDGETS.add(name);
}

export function fieldInfo(rawSchema: Schema, ui: UiSchema = {}): FieldInfo {
	const schema = retrieveSchema(rawSchema);
	const o = uiOptions(ui);
	const field = ui?.['ui:field'];
	const widget: string | undefined = typeof o.widget === 'string' ? o.widget : undefined;
	if (field !== undefined) return { display: 'unknown', reason: `ui:field "${field}"` };
	if (o.widget !== undefined && typeof o.widget !== 'string') return { display: 'unknown', reason: 'ui:widget' };
	if (widget === 'hidden') return { display: 'hidden', widget };
	if (widget && CUSTOM_WIDGETS.has(widget)) return { display: 'custom', widget };

	const unknownWidget = (): FieldInfo => ({ display: 'unknown', reason: `ui:widget "${widget}"`, widget });
	let type = schema.type;
	if (Array.isArray(type)) type = type.length === 2 && type.includes('null') ? type.find((t: string) => t !== 'null') : type[0];
	if (type === undefined) {
		if ('const' in schema) type = typeof schema.const === 'boolean' ? 'boolean' : typeof schema.const === 'number' ? 'number' : 'string';
		else if (Array.isArray(schema.enum)) type = 'string';
		else if (schema.properties) type = 'object';
	}

	switch (type) {
		case 'null':
			return widget ? unknownWidget() : { display: 'text' };
		case 'object':
			if (widget) return unknownWidget();
			return isObject(schema.properties) ? { display: 'group' } : { display: 'unknown', reason: 'object without properties' };
		case 'boolean':
			if (!widget || widget === 'checkbox') return { display: 'checkbox' };
			if (widget === 'radio') return { display: 'radio', widget };
			if (widget === 'select') return { display: 'select', widget };
			return unknownWidget();
		case 'array': {
			const items = isObject(schema.items) ? retrieveSchema(schema.items) : undefined;
			if (items && hasChoices(items)) {
				if (!widget || widget === 'checkboxes' || widget === 'select') return { display: 'multi_select', widget };
				return unknownWidget();
			}
			if (items && (items.type === 'object' || isObject(items.properties)) && isObject(items.properties)) {
				return widget ? unknownWidget() : { display: 'array_objects' };
			}
			return widget ? unknownWidget() : { display: 'unknown', reason: 'array' };
		}
		case 'number':
		case 'integer':
			if (hasChoices(schema)) {
				if (!widget || SELECT_WIDGETS.has(widget)) return { display: widget === 'radio' ? 'radio' : 'select', widget };
				return unknownWidget();
			}
			if (!widget || NUMBER_WIDGETS.has(widget)) return { display: 'number', widget };
			return unknownWidget();
		case 'string': {
			if (hasChoices(schema)) {
				if (!widget || SELECT_WIDGETS.has(widget)) return { display: widget === 'radio' ? 'radio' : 'select', widget };
				return unknownWidget();
			}
			const fmt = schema.format;
			if (widget && widget in DATE_WIDGETS) {
				return { display: DATE_WIDGETS[widget] === 'date' ? 'date' : DATE_WIDGETS[widget] === 'time' ? 'time' : 'datetime', widget };
			}
			if (widget === 'textarea' || widget === 'markdown') return { display: 'textarea', widget };
			if (widget && !STRING_WIDGETS.has(widget)) return unknownWidget();
			if (fmt === 'date') return { display: 'date', widget };
			if (fmt === 'date-time') return { display: 'datetime', widget };
			if (fmt === 'time') return { display: 'time', widget };
			if (fmt === 'data-url') return { display: 'unknown', reason: 'format "data-url"' };
			return { display: 'text_input', widget };
		}
	}
	return { display: 'unknown', reason: `type "${type}"` };
}

/** RJSF `orderProperties`, tolerant: unknown entries are ignored, missing properties go to `*` or the end. */
export function orderProperties(properties: string[], order: Json): string[] {
	if (!Array.isArray(order)) return properties;
	const set = new Set(properties);
	const listed = order.filter((p: Json) => p === '*' || set.has(p));
	const rest = properties.filter((p) => !listed.includes(p));
	const starAt = listed.indexOf('*');
	if (starAt === -1) return [...listed, ...rest];
	return [...listed.slice(0, starAt), ...rest, ...listed.slice(starAt + 1).filter((p: string) => p !== '*')];
}

export interface Choice {
	value: Json;
	label: string;
	disabled?: boolean;
}

/** RJSF `optionsList` for enum / oneOf / anyOf (+ ui:enumNames, ui:enumOrder, ui:enumDisabled). */
export function choicesOf(rawSchema: Schema, ui: UiSchema = {}): Choice[] {
	const schema = retrieveSchema(rawSchema);
	const o = uiOptions(ui);
	let out: Choice[] = [];
	if (Array.isArray(schema.enum)) {
		const names = o.enumNames;
		out = schema.enum.map((value: Json, i: number) => ({
			value,
			label: Array.isArray(names) ? names[i] || String(value) : (isObject(names) && names[String(value)]) || String(value)
		}));
	} else {
		const alt = schema.oneOf ?? schema.anyOf;
		if (Array.isArray(alt)) {
			out = alt.map((a: Json) => {
				const value = Array.isArray(a?.enum) && a.enum.length === 1 ? a.enum[0] : a?.const;
				return { value, label: a?.title ?? String(value) };
			});
		}
	}
	if (Array.isArray(o.enumOrder)) {
		const byKey = new Map(out.map((c) => [String(c.value), c]));
		const listed = new Set(o.enumOrder.filter((v: Json) => v !== '*').map(String));
		const rest = out.filter((c) => !listed.has(String(c.value)));
		out = o.enumOrder.flatMap((e: Json) => (e === '*' ? rest : byKey.has(String(e)) ? [byKey.get(String(e))!] : []));
	}
	if (Array.isArray(o.enumDisabled)) {
		out = out.map((c) => (o.enumDisabled.includes(c.value) ? { ...c, disabled: true } : c));
	}
	return out;
}

/** Boolean shown as radio/select: options from oneOf/enum, otherwise Ja/Nej. */
export function booleanChoices(schema: Schema, ui: UiSchema = {}): Choice[] {
	const c = choicesOf(schema, ui);
	if (c.length) return c;
	return [
		{ value: true, label: 'Ja' },
		{ value: false, label: 'Nej' }
	];
}

export function isInputDisplay(d: Display): boolean {
	return d !== 'text' && d !== 'group';
}
