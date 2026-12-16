<!-- group (B.4.3): an object with properties. The root object has no fieldset; nested groups do. -->
<script lang="ts">
	import SchemaField from './SchemaField.svelte';
	import Description from './Description.svelte';
	import FieldErrors from './FieldErrors.svelte';
	import { fieldId, getFormContext } from './context';
	import { retrieveSchema } from '../core/retrieve';
	import { orderProperties, uiOptions } from '../core/ui';
	import { isObject, type ErrorSchema, type Json, type Schema, type UiSchema } from '../core/utils';

	interface Props {
		schema: Schema;
		uiSchema: UiSchema;
		value: Json;
		path: string[];
		errors?: ErrorSchema;
		readonly: boolean;
		required?: boolean;
		root?: boolean;
		/** Label for a nested group (property name fallback). */
		name?: string;
		/** Overrides the legend, e.g. "Rater 2" for array items. */
		legend?: string;
	}

	let { schema, uiSchema, value, path, errors, readonly, required = false, root = false, name, legend }: Props = $props();

	const ctx = getFormContext();
	const id = $derived(fieldId(ctx.idPrefix, path));
	const resolved = $derived(retrieveSchema(schema, value));
	const opts = $derived(uiOptions(uiSchema));
	const names = $derived(orderProperties(Object.keys(isObject(resolved.properties) ? resolved.properties : {}), opts.order));
	const requiredList = $derived<string[]>(Array.isArray(resolved.required) ? resolved.required : []);
	const title = $derived(legend ?? (opts.title as string | undefined) ?? (resolved.title as string | undefined) ?? name);
	const description = $derived((opts.description as string | undefined) ?? (resolved.description as string | undefined));
	const markdown = $derived(
		!!(opts.enableMarkdownInDescription ?? uiOptions(ctx.rootUi['ui:globalOptions'] ?? {}).enableMarkdownInDescription)
	);
	const isReadonly = $derived(readonly || !!resolved.readOnly || !!opts.readonly);
	const groupErrors = $derived(root ? [] : ((errors?.__errors as string[] | undefined) ?? []));
	const describedBy = $derived(
		[description ? `${id}-desc` : '', groupErrors.length ? `${id}-err` : ''].filter(Boolean).join(' ') || undefined
	);
	const child = (n: string): Schema => (isObject(resolved.properties?.[n]) ? resolved.properties[n] : {});
	const childUi = (n: string): UiSchema => (isObject(uiSchema?.[n]) ? uiSchema[n] : {});
	const childErrors = (n: string): ErrorSchema | undefined => (isObject(errors?.[n]) ? (errors![n] as ErrorSchema) : undefined);
</script>

{#snippet fields()}
	{#each names as n (n)}
		<SchemaField
			name={n}
			schema={child(n)}
			uiSchema={childUi(n)}
			value={isObject(value) ? value[n] : undefined}
			path={[...path, n]}
			required={requiredList.includes(n)}
			errors={childErrors(n)}
			readonly={isReadonly}
		/>
	{/each}
{/snippet}

{#if root}
	<div class="pov-root">
		{#if title && opts.label !== false}<h2 class="pov-form__title">{title}</h2>{/if}
		{#if description}<Description id="{id}-desc" text={description} {markdown} class="pov-form__description" />{/if}
		{@render fields()}
	</div>
{:else}
	<fieldset class="pov-group" class:pov-has-error={groupErrors.length > 0} aria-describedby={describedBy} data-path={path.join('.')}>
		{#if title}
			<legend class:pov-sr-only={opts.label === false}>
				{title}{#if required && !isReadonly}<span class="pov-req" aria-hidden="true">*</span>{/if}
			</legend>
		{/if}
		<div class="pov-group__body">
			{#if description}<Description id="{id}-desc" text={description} {markdown} />{/if}
			<FieldErrors id="{id}-err" errors={groupErrors} />
			{@render fields()}
		</div>
	</fieldset>
{/if}
