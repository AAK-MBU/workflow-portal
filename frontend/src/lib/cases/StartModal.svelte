<script lang="ts">
	/**
	 * The start form of a workflow type, defined on the model's message start event
	 * in Spiff. The API validates the data; its errors are shown at the fields and
	 * the entered values are kept.
	 */
	import { BffError, errorMessage, postJson } from '$lib/api';
	import ActionButton from '$lib/actions/ActionButton.svelte';
	import ErrorBanner from '$lib/ErrorBanner.svelte';
	import { JsonForm, toSubmitData, type ErrorSchema } from '$lib/forms';
	import CloseIcon from '$lib/Icons/Close.svelte';
	import { startFormErrors } from './start';
	import type { StartForm } from './types';

	let {
		url,
		workflow,
		label,
		form,
		onclose,
		onstarted
	}: {
		url: string;
		workflow: string;
		label: string;
		form: StartForm;
		onclose: () => void;
		onstarted: () => void;
	} = $props();

	const schema = $derived(form.schema ?? {});
	const uiSchema = $derived(form.uiSchema ?? {});
	const title = $derived(typeof schema.title === 'string' ? schema.title : `Start ${label}`);

	let formData = $state<Record<string, unknown>>({});
	let extraErrors = $state<ErrorSchema | undefined>(undefined);
	let error = $state<string | null>(null);
	let busy = $state(false);
	let dialogEl: HTMLDivElement | undefined = $state();

	$effect(() => dialogEl?.focus());

	async function submit() {
		if (busy) return;
		busy = true;
		error = null;
		extraErrors = undefined;
		try {
			await postJson(url, { workflow, formData: toSubmitData(schema, uiSchema, $state.snapshot(formData)) });
		} catch (e) {
			const invalid = startFormErrors(e);
			if (invalid) extraErrors = invalid;
			else error = e instanceof BffError && e.status === 400 ? 'Workflowet kan ikke startes på sagen.' : errorMessage(e, 'Workflowet kunne ikke startes. Prøv igen.');
			return;
		} finally {
			busy = false;
		}
		onstarted();
	}
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && !busy && onclose()} />

<div class="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-neutral-900/40 p-4 pt-10">
	<div
		bind:this={dialogEl}
		tabindex="-1"
		class="w-full max-w-lg rounded-md border border-neutral-300 bg-white shadow-xl outline-none dark:border-neutral-800 dark:bg-gray-900 dark:text-white"
		role="dialog"
		aria-modal="true"
		aria-labelledby="start-title"
	>
		<div class="flex items-center justify-between gap-3 rounded-t-md border-b border-neutral-300 bg-gray-200 p-3 font-medium dark:border-neutral-800 dark:bg-gray-800 dark:text-white">
			<h2 id="start-title">{title}</h2>
			<button
				type="button"
				class="flex h-8 w-8 cursor-pointer items-center justify-center rounded-md text-gray-800 hover:bg-violet-300 disabled:opacity-60 dark:text-gray-300 dark:hover:bg-violet-600"
				aria-label="Luk"
				disabled={busy}
				onclick={onclose}
			>
				<CloseIcon />
			</button>
		</div>
		<div class="grid max-h-[60vh] gap-4 overflow-y-auto p-4">
			{#if error}<ErrorBanner errorMessage={error} />{/if}
			<JsonForm {schema} {uiSchema} bind:formData {extraErrors} disabled={busy} />
		</div>
		<div class="flex justify-end border-t border-neutral-400 px-4 py-3 dark:border-neutral-700">
			<ActionButton action={{ ref: 'start', label: 'Start', style: 'primary' }} loading={busy} disabled={busy} onpress={() => void submit()} />
		</div>
	</div>
</div>
