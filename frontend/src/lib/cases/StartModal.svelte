<script lang="ts">
	/**
	 * "Start nyt flow": choose the workflow type, then fill in its start form, defined on the model's message
	 * start event in Spiff. The API validates the data; its errors are shown at the fields and the entered
	 * values are kept. A type without a start form starts at once.
	 */
	import { BffError, bffJson, errorMessage, postJson } from '$lib/api';
	import ActionButton from '$lib/actions/ActionButton.svelte';
	import ErrorBanner from '$lib/ErrorBanner.svelte';
	import { JsonForm, toSubmitData, type ErrorSchema } from '$lib/forms';
	import CloseIcon from '$lib/Icons/Close.svelte';
	import Spinner from '$lib/ui/Spinner.svelte';
	import DocumentPicker, { setDocumentsUrl } from './DocumentPicker.svelte';
	import { startFormErrors } from './start';
	import type { StartForm, WorkflowType } from './types';

	let {
		url,
		documentsUrl,
		workflows,
		onclose,
		onstarted
	}: {
		url: string;
		documentsUrl: string;
		workflows: WorkflowType[];
		onclose: () => void;
		onstarted: (label: string) => void;
	} = $props();

	// svelte-ignore state_referenced_locally
	setDocumentsUrl(documentsUrl);
	const widgets = { 'sbsys-documents': DocumentPicker };

	// svelte-ignore state_referenced_locally
	let chosen = $state<string>(workflows.length === 1 ? workflows[0].key : '');
	let form = $state<StartForm | null>(null);
	let loadingForm = $state(false);
	let formData = $state<Record<string, unknown>>({});
	let extraErrors = $state<ErrorSchema | undefined>(undefined);
	let error = $state<string | null>(null);
	let busy = $state(false);
	let dialogEl: HTMLDivElement | undefined = $state();

	const workflow = $derived(workflows.find((w) => w.key === chosen) ?? null);
	const schema = $derived(form?.schema ?? {});
	const uiSchema = $derived(form?.uiSchema ?? {});

	$effect(() => dialogEl?.focus());

	let seq = 0;
	$effect(() => {
		const key = chosen;
		form = null;
		formData = {};
		extraErrors = undefined;
		error = null;
		if (!key) return;
		const my = ++seq;
		loadingForm = true;
		bffJson<StartForm>(`${url}/${encodeURIComponent(key)}/start-form`)
			.then((f) => {
				if (my === seq) form = f;
			})
			.catch((e) => {
				if (my === seq) error = errorMessage(e, 'Startformularen kunne ikke hentes.');
			})
			.finally(() => {
				if (my === seq) loadingForm = false;
			});
	});

	async function submit() {
		if (busy || !workflow) return;
		busy = true;
		error = null;
		extraErrors = undefined;
		try {
			const body: Record<string, unknown> = { workflow: workflow.key };
			if (form?.schema) body.formData = toSubmitData(schema, uiSchema, $state.snapshot(formData));
			await postJson(url, body);
		} catch (e) {
			const invalid = startFormErrors(e);
			if (invalid) extraErrors = invalid;
			else error = e instanceof BffError && e.status === 400 ? 'Workflowet kan ikke startes på sagen.' : errorMessage(e, 'Workflowet kunne ikke startes. Prøv igen.');
			return;
		} finally {
			busy = false;
		}
		onstarted(workflow.label);
	}
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && !busy && onclose()} />

<div class="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-neutral-900/40 p-4 pt-10">
	<div
		bind:this={dialogEl}
		tabindex="-1"
		class="w-full max-w-2xl rounded-md border border-neutral-300 bg-white shadow-xl outline-none dark:border-neutral-800 dark:bg-gray-900 dark:text-white"
		role="dialog"
		aria-modal="true"
		aria-labelledby="start-title"
	>
		<div class="flex items-center justify-between gap-3 rounded-t-md border-b border-neutral-300 bg-gray-200 p-3 font-medium dark:border-neutral-800 dark:bg-gray-800 dark:text-white">
			<h2 id="start-title">Start nyt flow</h2>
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
		<div class="grid max-h-[70vh] gap-4 overflow-y-auto p-4">
			{#if error}<ErrorBanner errorMessage={error} />{/if}
			<div class="grid gap-1">
				<label class="font-medium" for="start-type">1. Vælg flowtype</label>
				<select id="start-type" class="rounded-md border border-neutral-300 bg-white px-2 py-1.5 dark:border-neutral-700 dark:bg-gray-950" bind:value={chosen} disabled={busy}>
					<option value="">Vælg flowtype …</option>
					{#each workflows as w (w.key)}<option value={w.key}>{w.label}</option>{/each}
				</select>
			</div>
			{#if workflow}
				<div class="grid gap-2">
					<h3 class="font-medium">2. Oplysninger til {workflow.label}</h3>
					{#if loadingForm}
						<Spinner />
					{:else if form?.schema}
						<JsonForm {schema} {uiSchema} bind:formData {extraErrors} disabled={busy} {widgets} />
					{:else if form}
						<p class="text-sm">{workflow.label} har ingen startformular og startes med det samme.</p>
					{/if}
				</div>
			{/if}
		</div>
		<div class="flex justify-end border-t border-neutral-400 px-4 py-3 dark:border-neutral-700">
			<ActionButton action={{ ref: 'start', label: 'Start flow', style: 'primary' }} loading={busy} disabled={busy || !form} onpress={() => void submit()} />
		</div>
	</div>
</div>
