<!--
  JsonForm: renders a Spiff/RJSF form (schema + uiSchema) per the B.4 contract and keeps `formData` exactly as
  RJSF 6.5 would (defaults on open and on change, omitExtraData + liveOmit, null for display fields).
  No client validation (K5.4); `extraErrors` (RJSF ErrorSchema) is shown at field, group and top (K5.5).
-->
<script lang="ts">
	import { untrack } from 'svelte';
	import '../forms.css';
	import ObjectField from './ObjectField.svelte';
	import type { Component } from 'svelte';
	import { setFormContext, type WidgetProps } from './context';
	import { registerWidget } from '../core/ui';
	import { applyDefaults, fillNullFields, unknownRequiredFields, walkFields } from '../core/submit';
	import { omitExtraData } from '../core/omit';
	import { assocIn, deepEqual, isObject, type ErrorSchema, type Json, type Schema, type UiSchema } from '../core/utils';

	interface Props {
		schema: Schema;
		uiSchema?: UiSchema;
		formData?: Json;
		extraErrors?: ErrorSchema;
		disabled?: boolean;
		/** Host-rendered widgets by `ui:widget` name (e.g. a document picker). */
		widgets?: Record<string, Component<WidgetProps>>;
	}

	let { schema, uiSchema = {}, formData = $bindable({}), extraErrors = undefined, disabled = false, widgets = {} }: Props = $props();

	// svelte-ignore state_referenced_locally
	for (const name of Object.keys(widgets)) registerWidget(name);

	const idPrefix = $props.id();

	/** RJSF on open: getDefaultFormState, and NullField sets null for display fields. */
	function normalize(fd: Json): Json {
		const s = schema ?? {};
		return fillNullFields(s, uiSchema ?? {}, applyDefaults(s, isObject(fd) ? fd : {}));
	}

	// The value this component last wrote; anything else in `formData` comes from the host.
	let own: Json = (formData = normalize(formData));
	let lastSchema: Schema = untrack(() => schema);

	// RJSF recomputes its state when the schema or formData props change (e.g. a new view, or the API sending
	// the user's values back with extraErrors): defaults are applied again, values from the host are kept.
	$effect.pre(() => {
		const s = schema;
		const fd = formData;
		untrack(() => {
			// formData may come back as the host's $state proxy, so compare by value
			if (s !== lastSchema || (fd !== own && !deepEqual(fd, own))) {
				lastSchema = s;
				own = normalize(fd);
				if (!deepEqual(own, fd)) formData = own;
			}
		});
	});

	/** RJSF onChange: new value -> getDefaultFormState -> omitExtraData (liveOmit). */
	function setValue(path: string[], value: Json) {
		const s = schema ?? {};
		let next = assocIn(isObject(formData) ? formData : {}, path, value);
		next = applyDefaults(s, next);
		next = omitExtraData(s, next);
		own = formData = fillNullFields(s, uiSchema ?? {}, next);
	}

	setFormContext({
		idPrefix,
		get disabled() {
			return disabled;
		},
		get rootUi() {
			return uiSchema ?? {};
		},
		get widgets() {
			return widgets;
		},
		setValue
	});

	const unknownRequired = $derived(unknownRequiredFields(schema ?? {}, uiSchema ?? {}, formData));

	/** Errors whose path is not shown at a field (root __errors, hidden fields, paths outside the form). */
	const topErrors = $derived.by(() => {
		const out: string[] = [];
		const es = extraErrors;
		if (!isObject(es)) return out;
		if (Array.isArray(es.__errors)) out.push(...es.__errors.map(String));
		const shown = new Map<string, string>();
		const labels = new Map<string, string>();
		walkFields(schema ?? {}, uiSchema ?? {}, formData, (f) => {
			const key = f.path.join('.');
			labels.set(key, (f.ui?.['ui:title'] as string) ?? (f.schema.title as string) ?? f.path[f.path.length - 1]);
			if (f.display !== 'hidden') shown.set(key, key);
		});
		const visit = (node: Json, path: string[]) => {
			if (!isObject(node)) return;
			for (const [k, v] of Object.entries(node)) {
				if (k === '__errors') continue;
				const p = [...path, k];
				const key = p.join('.');
				if (isObject(v) && Array.isArray(v.__errors) && v.__errors.length && !shown.has(key)) {
					const label = labels.get(key) ?? key;
					out.push(...v.__errors.map((m: Json) => `${label}: ${m}`));
				}
				visit(v, p);
			}
		};
		visit(es, []);
		return out;
	});
</script>

<form class="pov-form" novalidate onsubmit={(e) => e.preventDefault()} aria-describedby={topErrors.length ? `${idPrefix}-top-errors` : undefined}>
	{#if topErrors.length}
		<div class="pov-root-errors" role="alert" id="{idPrefix}-top-errors">
			{#each topErrors as msg, i (i)}<p>{msg}</p>{/each}
		</div>
	{/if}
	<ObjectField
		schema={schema ?? {}}
		uiSchema={uiSchema ?? {}}
		value={formData}
		path={[]}
		errors={extraErrors}
		readonly={false}
		root
	/>
	{#if unknownRequired.length}
		<p class="pov-unknown-required" aria-live="polite">
			{unknownRequired.length === 1
				? 'Et obligatorisk felt kan ikke vises her.'
				: `${unknownRequired.length} obligatoriske felter kan ikke vises her.`}
		</p>
	{/if}
</form>
