<!--
  One field. Chooses the display from ui:widget, type and format (B.4.3); anything else is unknown (K5.7)
  and renders as title + description without an input.
-->
<script lang="ts">
	import ObjectField from './ObjectField.svelte';
	import ArrayObjectsField from './ArrayObjectsField.svelte';
	import NumberInput from './NumberInput.svelte';
	import Description from './Description.svelte';
	import FieldErrors from './FieldErrors.svelte';
	import { fieldId, getFormContext } from './context';
	import { retrieveSchema } from '../core/retrieve';
	import { booleanChoices, choicesOf, fieldInfo, uiOptions, type Choice } from '../core/ui';
	import { deepEqual, isObject, type ErrorSchema, type Json, type Schema, type UiSchema } from '../core/utils';

	interface Props {
		name: string;
		schema: Schema;
		uiSchema: UiSchema;
		value: Json;
		path: string[];
		required: boolean;
		errors?: ErrorSchema;
		readonly: boolean;
	}

	let { name, schema, uiSchema, value, path, required, errors, readonly }: Props = $props();

	const ctx = getFormContext();
	const resolved = $derived(retrieveSchema(schema, value));
	const info = $derived(fieldInfo(resolved, uiSchema));
	const opts = $derived(uiOptions(uiSchema));
	const id = $derived(fieldId(ctx.idPrefix, path));
	const label = $derived(String((opts.title as string | undefined) ?? resolved.title ?? name));
	const description = $derived((opts.description as string | undefined) ?? (resolved.description as string | undefined));
	const help = $derived(opts.help as string | undefined);
	const placeholder = $derived(opts.placeholder as string | undefined);
	const markdown = $derived(
		!!(opts.enableMarkdownInDescription ?? uiOptions(ctx.rootUi['ui:globalOptions'] ?? {}).enableMarkdownInDescription)
	);
	const isReadonly = $derived(readonly || !!resolved.readOnly || !!opts.readonly);
	const isDisabled = $derived(ctx.disabled || !!opts.disabled);
	const showReq = $derived(required && !isReadonly);
	const hideLabel = $derived(opts.label === false);
	const errs = $derived<string[]>(Array.isArray(errors?.__errors) ? errors!.__errors!.map(String) : []);
	const invalid = $derived(errs.length > 0);
	const describedBy = $derived(
		[description ? `${id}-desc` : '', help ? `${id}-help` : '', invalid ? `${id}-err` : ''].filter(Boolean).join(' ') ||
			undefined
	);
	const choices = $derived.by<Choice[]>(() => {
		const d = info.display;
		if (d === 'multi_select') return choicesOf(isObject(resolved.items) ? resolved.items : {}, uiSchema);
		if (d === 'select' || d === 'radio') {
			return resolved.type === 'boolean' ? booleanChoices(resolved, uiSchema) : choicesOf(resolved, uiSchema);
		}
		return [];
	});
	const selectedIndex = $derived(choices.findIndex((c) => deepEqual(c.value, value)));
	const autoSelect = $derived(
		info.widget === 'auto-select-single-option' || opts['auto-select-single-option'] === true || opts.autoSelectSingleOption === true
	);

	function change(v: Json) {
		ctx.setValue(path, v);
	}
	/** RJSF emptyValue: an empty input has no value (B.4.5). */
	function changeText(v: string) {
		change(v === '' ? (opts.emptyValue as Json) : v);
	}

	// Spiff auto-select-single-option: one option and no value -> select it.
	$effect(() => {
		if (autoSelect && choices.length === 1 && value === undefined && !isReadonly && !isDisabled) change(choices[0].value);
	});

	/* date-time like RJSF's DateTimeWidget: shown in local time, stored as UTC ISO string. */
	const pad = (n: number, l = 2) => String(n).padStart(l, '0');
	function utcToLocal(v: Json): string {
		if (typeof v !== 'string' || !v) return '';
		const d = new Date(v);
		if (isNaN(d.getTime())) return '';
		const s = `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
		return d.getSeconds() ? `${s}:${pad(d.getSeconds())}` : s;
	}
	function localToUtc(v: string): string | undefined {
		if (!v) return undefined;
		const d = new Date(v);
		return isNaN(d.getTime()) ? undefined : d.toJSON();
	}
	/* time like RJSF's TimeWidget: "14:30" -> "14:30:00". */
	const toTime = (v: string) => (!v ? undefined : v.length === 5 ? `${v}:00` : v);

	function toggle(choice: Choice, checked: boolean) {
		const cur: Json[] = Array.isArray(value) ? value : [];
		const sel = checked ? [...cur, choice.value] : cur.filter((x) => !deepEqual(x, choice.value));
		// RJSF keeps the order of the options
		change(choices.map((c) => c.value).filter((cv) => sel.some((s) => deepEqual(s, cv))));
	}
</script>

{#snippet labelEl()}
	<label for={id} class="pov-label" class:pov-sr-only={hideLabel}
		>{label}{#if showReq}<span class="pov-req" aria-hidden="true">*</span>{/if}</label
	>
{/snippet}
{#snippet descEl()}
	{#if description}<Description id="{id}-desc" text={description} {markdown} />{/if}
{/snippet}
{#snippet tail()}
	{#if help}<div id="{id}-help" class="pov-help">{help}</div>{/if}
	<FieldErrors id="{id}-err" errors={errs} />
{/snippet}

{#if info.display === 'group'}
	<ObjectField schema={resolved} {uiSchema} {value} {path} {errors} {readonly} {required} {name} />
{:else if info.display === 'array_objects'}
	<ArrayObjectsField schema={resolved} {uiSchema} {value} {path} {errors} readonly={isReadonly} {required} {name} />
{:else if info.display === 'hidden'}
	<!-- ui:widget hidden: not shown, the value is still sent (B.4.2) -->
{:else if info.display === 'unknown'}
	<div class="pov-field pov-fallback" class:pov-has-error={invalid} data-path={path.join('.')} data-reason={info.reason}>
		<div class="pov-fallback__text">
			<span id="{id}-label" class="pov-fallback__title">{label}</span>
			{#if description}
				<span aria-hidden="true"> · </span><Description id="{id}-desc" text={description} {markdown} class="pov-fallback__desc" />
			{/if}
		</div>
		{#if showReq}<span class="pov-fallback__req">Obligatorisk</span>{/if}
		<FieldErrors id="{id}-err" errors={errs} />
	</div>
{:else if info.display === 'text'}
	<div class="pov-field pov-text" class:pov-has-error={invalid} data-path={path.join('.')}>
		{#if resolved.title || opts.title}<div class="pov-text__title" id="{id}-label">{label}</div>{/if}
		{@render descEl()}
		{@render tail()}
	</div>
{:else if info.display === 'checkbox'}
	<div class="pov-field" class:pov-has-error={invalid} data-path={path.join('.')}>
		{@render descEl()}
		<label class="pov-check">
			<input
				{id}
				type="checkbox"
				checked={value === true}
				disabled={isDisabled || isReadonly}
				aria-invalid={invalid || undefined}
				aria-required={showReq || undefined}
				aria-describedby={describedBy}
				onchange={(e) => change(e.currentTarget.checked)}
			/>
			<span class:pov-sr-only={hideLabel}>{label}{#if showReq}<span class="pov-req" aria-hidden="true">*</span>{/if}</span>
		</label>
		{@render tail()}
	</div>
{:else if info.display === 'radio' || info.display === 'multi_select'}
	<fieldset
		class="pov-field pov-choicegroup"
		class:pov-has-error={invalid}
		aria-describedby={describedBy}
		data-path={path.join('.')}
		{id}
	>
		<legend class="pov-label" class:pov-sr-only={hideLabel}
			>{label}{#if showReq}<span class="pov-req" aria-hidden="true">*</span>{/if}</legend
		>
		{@render descEl()}
		<div class="pov-choices" class:pov-choices--inline={info.display === 'radio' ? opts.inline !== false : opts.inline === true}>
			{#each choices as c, i (i)}
				<label class="pov-check">
					{#if info.display === 'radio'}
						<input
							type="radio"
							name={id}
							value={String(i)}
							checked={i === selectedIndex}
							disabled={isDisabled || isReadonly || c.disabled}
							onchange={() => change(c.value)}
						/>
					{:else}
						<input
							type="checkbox"
							value={String(i)}
							checked={Array.isArray(value) && value.some((x) => deepEqual(x, c.value))}
							aria-invalid={invalid || undefined}
							disabled={isDisabled || isReadonly || c.disabled}
							onchange={(e) => toggle(c, e.currentTarget.checked)}
						/>
					{/if}
					<span>{c.label}</span>
				</label>
			{/each}
		</div>
		{@render tail()}
	</fieldset>
{:else}
	<div class="pov-field" class:pov-has-error={invalid} data-path={path.join('.')}>
		{@render labelEl()}
		{@render descEl()}
		{#if info.display === 'select'}
			<select
				{id}
				class="pov-select"
				disabled={isDisabled || isReadonly}
				aria-invalid={invalid || undefined}
				aria-required={showReq || undefined}
				aria-describedby={describedBy}
				onchange={(e) => {
					const v = e.currentTarget.value;
					change(v === '' ? undefined : choices[Number(v)]?.value);
				}}
			>
				{#if resolved.default === undefined}
					<option value="" selected={selectedIndex === -1}>{placeholder ?? 'Vælg …'}</option>
				{/if}
				{#each choices as c, i (i)}
					<option value={String(i)} selected={i === selectedIndex} disabled={c.disabled}>{c.label}</option>
				{/each}
			</select>
		{:else if info.display === 'custom' && info.widget && ctx.widgets[info.widget]}
			{@const Widget = ctx.widgets[info.widget]}
			<Widget {id} schema={resolved} {value} disabled={isDisabled} readonly={isReadonly} {invalid} {describedBy} onchange={change} />
		{:else if info.display === 'textarea'}
			<textarea
				{id}
				class="pov-textarea"
				rows={Number(opts.rows ?? 4)}
				{placeholder}
				readonly={isReadonly}
				disabled={isDisabled}
				aria-invalid={invalid || undefined}
				aria-required={showReq || undefined}
				aria-describedby={describedBy}
				value={typeof value === 'string' ? value : value == null ? '' : String(value)}
				oninput={(e) => changeText(e.currentTarget.value)}
			></textarea>
		{:else if info.display === 'number'}
			<NumberInput
				{id}
				{value}
				integer={resolved.type === 'integer'}
				allowNegative={typeof resolved.minimum !== 'number' || resolved.minimum < 0}
				decimals={typeof opts.decimals === 'number' ? opts.decimals : undefined}
				currency={opts.currency === true ? 'kr.' : typeof opts.currency === 'string' ? opts.currency : undefined}
				{placeholder}
				readonly={isReadonly}
				disabled={isDisabled}
				{invalid}
				required={showReq}
				{describedBy}
				onchange={change}
			/>
		{:else if info.display === 'date'}
			<input
				{id}
				type="date"
				class="pov-input"
				readonly={isReadonly}
				disabled={isDisabled}
				aria-invalid={invalid || undefined}
				aria-required={showReq || undefined}
				aria-describedby={describedBy}
				value={typeof value === 'string' ? value.slice(0, 10) : ''}
				onchange={(e) => change(e.currentTarget.value || undefined)}
			/>
		{:else if info.display === 'datetime'}
			<input
				{id}
				type="datetime-local"
				class="pov-input"
				readonly={isReadonly}
				disabled={isDisabled}
				aria-invalid={invalid || undefined}
				aria-required={showReq || undefined}
				aria-describedby={describedBy}
				value={utcToLocal(value)}
				onchange={(e) => change(localToUtc(e.currentTarget.value))}
			/>
		{:else if info.display === 'time'}
			<input
				{id}
				type="time"
				class="pov-input"
				readonly={isReadonly}
				disabled={isDisabled}
				aria-invalid={invalid || undefined}
				aria-required={showReq || undefined}
				aria-describedby={describedBy}
				value={typeof value === 'string' ? value : ''}
				onchange={(e) => change(toTime(e.currentTarget.value))}
			/>
		{:else}
			<input
				{id}
				type="text"
				class="pov-input"
				inputmode={resolved.format === 'email' ? 'email' : resolved.format === 'uri' ? 'url' : undefined}
				autocomplete={opts.autocomplete as AutoFill | undefined}
				{placeholder}
				readonly={isReadonly}
				disabled={isDisabled}
				aria-invalid={invalid || undefined}
				aria-required={showReq || undefined}
				aria-describedby={describedBy}
				value={value == null ? '' : String(value)}
				oninput={(e) => changeText(e.currentTarget.value)}
			/>
		{/if}
		{@render tail()}
	</div>
{/if}
