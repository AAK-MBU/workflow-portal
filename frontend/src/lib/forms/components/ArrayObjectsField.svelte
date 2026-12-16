<!--
  Repeated rows (array of objects), as in B.7 "Udbetaling i rater". Errors are addressed by index:
  { rater: { "1": { beloeb: { __errors: [...] } } } }. Rows can be added/removed like RJSF's ArrayField
  (ui:options addable/removable, minItems/maxItems respected).
-->
<script lang="ts">
	import ObjectField from './ObjectField.svelte';
	import Description from './Description.svelte';
	import FieldErrors from './FieldErrors.svelte';
	import { fieldId, getFormContext } from './context';
	import { getDefaultFormState } from '../core/defaults';
	import { uiOptions } from '../core/ui';
	import { isObject, type ErrorSchema, type Json, type Schema, type UiSchema } from '../core/utils';

	interface Props {
		schema: Schema;
		uiSchema: UiSchema;
		value: Json;
		path: string[];
		errors?: ErrorSchema;
		readonly: boolean;
		required: boolean;
		name: string;
	}
	let { schema, uiSchema, value, path, errors, readonly, required, name }: Props = $props();

	const ctx = getFormContext();
	const id = $derived(fieldId(ctx.idPrefix, path));
	const opts = $derived(uiOptions(uiSchema));
	const items = $derived<Json[]>(Array.isArray(value) ? value : []);
	const itemSchema = $derived<Schema>(isObject(schema.items) ? schema.items : {});
	const itemUi = $derived<UiSchema>(isObject(uiSchema?.items) ? uiSchema.items : {});
	const title = $derived(String((opts.title as string | undefined) ?? schema.title ?? name));
	const itemTitle = $derived(String((itemUi['ui:title'] as string | undefined) ?? itemSchema.title ?? title));
	const description = $derived((opts.description as string | undefined) ?? (schema.description as string | undefined));
	const errs = $derived<string[]>(Array.isArray(errors?.__errors) ? errors!.__errors!.map(String) : []);
	const locked = $derived(readonly || ctx.disabled || !!opts.disabled);
	const canAdd = $derived(
		!locked && opts.addable !== false && (typeof schema.maxItems !== 'number' || items.length < schema.maxItems)
	);
	const canRemove = $derived(
		!locked && opts.removable !== false && (typeof schema.minItems !== 'number' || items.length > schema.minItems)
	);
	const describedBy = $derived(
		[description ? `${id}-desc` : '', errs.length ? `${id}-err` : ''].filter(Boolean).join(' ') || undefined
	);

	function add() {
		ctx.setValue(path, [...items, getDefaultFormState(itemSchema, undefined) ?? {}]);
	}
	function remove(i: number) {
		ctx.setValue(
			path,
			items.filter((_x, j) => j !== i)
		);
	}
</script>

<fieldset class="pov-field pov-group pov-array" class:pov-has-error={errs.length > 0} aria-describedby={describedBy} data-path={path.join('.')}>
	<legend>{title}{#if required && !readonly}<span class="pov-req" aria-hidden="true">*</span>{/if}</legend>
	<div class="pov-group__body">
		{#if description}<Description id="{id}-desc" text={description} />{/if}
		<FieldErrors id="{id}-err" errors={errs} />
		{#each items as item, i (i)}
			<div class="pov-array__item">
				<ObjectField
					schema={itemSchema}
					uiSchema={itemUi}
					value={item}
					path={[...path, String(i)]}
					errors={isObject(errors?.[String(i)]) ? (errors![String(i)] as ErrorSchema) : undefined}
					{readonly}
					legend="{itemTitle} {i + 1}"
				/>
				{#if canRemove}
					<button type="button" class="pov-array__remove" onclick={() => remove(i)}>Fjern {itemTitle.toLowerCase()} {i + 1}</button>
				{/if}
			</div>
		{/each}
		{#if canAdd}
			<button type="button" class="pov-array__add" onclick={add}>Tilføj {itemTitle.toLowerCase()}</button>
		{/if}
	</div>
</fieldset>
