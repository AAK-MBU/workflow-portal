import { getContext, setContext, type Component } from 'svelte';
import type { Json, Schema, UiSchema } from '../core/utils';

/** Props for a host widget (JsonForm `widgets`). `onchange(undefined)` clears the value. */
export interface WidgetProps {
	id: string;
	schema: Schema;
	value: Json;
	disabled: boolean;
	readonly: boolean;
	invalid: boolean;
	describedBy?: string;
	onchange: (value: Json) => void;
}

export interface FormContext {
	readonly idPrefix: string;
	readonly disabled: boolean;
	readonly rootUi: UiSchema;
	readonly widgets: Record<string, Component<WidgetProps>>;
	setValue(path: string[], value: Json): void;
}

const KEY = Symbol('pov2-forms');

export const setFormContext = (ctx: FormContext) => setContext(KEY, ctx);
export const getFormContext = () => getContext<FormContext>(KEY);

export function fieldId(prefix: string, path: string[]): string {
	return `${prefix}-${path.map((p) => String(p).replace(/[^A-Za-z0-9_-]/g, '_')).join('__') || 'root'}`;
}
