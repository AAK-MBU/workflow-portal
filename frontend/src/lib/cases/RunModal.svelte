<script lang="ts">
	/**
	 * The run view: one run on its own, with facts and steps. Opened with "Åbn workflow" in the
	 * overview, from a row on the case page, or by a link (?run=<id>). Users who are only assigned
	 * to the run see it here and not the case. The step popup and the form open on top of it.
	 */
	import { untrack } from 'svelte';
	import { BffError, bffJson, errorMessage } from '$lib/api';
	import { ActionController } from '$lib/actions/controller.svelte';
	import { closePopovers } from '$lib/actions/popovers';
	import ViewModal from '$lib/actions/ViewModal.svelte';
	import ErrorBanner from '$lib/ErrorBanner.svelte';
	import CloseIcon from '$lib/Icons/Close.svelte';
	import StepButton from '$lib/overview/StepButton.svelte';
	import { fmtDate, fmtDateTime, runChip, runWaitText, stepLabel } from '$lib/overview/status';
	import Spinner from '$lib/ui/Spinner.svelte';
	import type { RunView } from './types';

	let { runId, onclose, onchanged }: { runId: number; onclose: () => void; onchanged: () => void } = $props();

	let data = $state<RunView | null>(null);
	let error = $state<string | null>(null);
	let dialogEl: HTMLDivElement | undefined = $state();
	let seq = 0;

	async function load() {
		const my = ++seq;
		try {
			const result = await bffJson<RunView>(`/bff/runs/${runId}`);
			if (my !== seq) return;
			data = result;
			error = null;
		} catch (e) {
			if (my !== seq) return;
			error =
				e instanceof BffError && e.status === 404
					? 'Forløbet findes ikke, eller du har ikke adgang til det.'
					: errorMessage(e);
		}
	}

	function changed() {
		void load();
		onchanged();
	}

	const controller = new ActionController(() => data?.urls.actions ?? '', changed, closePopovers);

	$effect(() => {
		void runId;
		untrack(() => {
			data = null;
			error = null;
			void load();
		});
	});
	$effect(() => dialogEl?.focus());

	const run = $derived(data?.run ?? null);
	const facts = $derived(
		run
			? [
					['Sags-id', (run.meta?.case_number as string) ?? run.case_id ?? '–'],
					['Navn', (run.meta?.navn as string) ?? '–'],
					['Enhed', (run.meta?.enhed as string) ?? '–'],
					['Startet', fmtDateTime(run.created_at)],
					['Sidste tidsfrist', fmtDate(run.deadline)],
					['Status', [runChip(run).label, runWaitText(run)].filter(Boolean).join(' · ')]
				]
			: []
	);

	// Capture phase: the form on top handles Escape itself, and an open popup closes first.
	function onKeydown(e: KeyboardEvent) {
		if (e.key !== 'Escape' || controller.modal || controller.busy) return;
		if (document.querySelector(':popover-open')) return;
		onclose();
	}
</script>

<svelte:window onkeydowncapture={onKeydown} />

<div class="fixed inset-0 z-30 flex items-start justify-center overflow-y-auto bg-neutral-900/60 px-4 py-12">
	<div
		bind:this={dialogEl}
		tabindex="-1"
		class="w-full max-w-4xl rounded-md border border-neutral-300 bg-white shadow-xl outline-none dark:border-neutral-800 dark:bg-gray-950 dark:text-white"
		role="dialog"
		aria-modal="true"
		aria-labelledby="run-title"
		aria-busy={!run && !error ? 'true' : undefined}
	>
		<div class="flex items-start justify-between gap-3 border-b border-neutral-300 p-5 dark:border-neutral-800">
			<div>
				<h2 id="run-title" class="text-xl font-bold">{run?.process_name ?? 'Forløb'}</h2>
				{#if run}
					<dl class="mt-3 flex flex-wrap gap-x-7 gap-y-2">
						{#each facts as [label, value] (label)}
							<div>
								<dt class="text-xs text-neutral-600 dark:text-neutral-400">{label}</dt>
								<dd class="text-sm font-medium">{value}</dd>
							</div>
						{/each}
					</dl>
				{/if}
			</div>
			<button
				type="button"
				class="flex h-8 w-8 shrink-0 cursor-pointer items-center justify-center rounded-md text-gray-800 hover:bg-violet-300 dark:text-gray-300 dark:hover:bg-violet-600"
				aria-label="Luk forløbet"
				onclick={onclose}
			>
				<CloseIcon />
			</button>
		</div>
		<div class="p-5">
			{#if error}<ErrorBanner errorMessage={error} />{/if}
			{#if run}
				<p class="mb-4 text-sm text-neutral-600 dark:text-neutral-400">Klik på et step for at se detaljer og handlinger.</p>
				<ol class="grid grid-cols-[repeat(auto-fit,minmax(140px,1fr))] gap-x-3 gap-y-5">
					{#each run.steps as step, i (step.id)}
						<li class="flex flex-col items-center gap-1 text-center">
							<StepButton {step} columnName={step.name ?? `Step ${i + 1}`} {controller} onRerun={changed} />
							<span class="text-xs text-neutral-600 dark:text-neutral-400">Step {i + 1}</span>
							<span class="text-sm font-semibold">{step.name}</span>
							<span class="text-xs">{stepLabel(step)}</span>
							{#if step.finished_at}
								<span class="text-xs text-neutral-600 dark:text-neutral-400">{fmtDateTime(step.finished_at)}</span>
							{:else if step.due_date}
								<span class="text-xs {step.overdue ? 'font-semibold text-orange-700 dark:text-orange-300' : 'text-neutral-600 dark:text-neutral-400'}">Tidsfrist {fmtDate(step.due_date)}</span>
							{/if}
						</li>
					{/each}
				</ol>
			{:else if !error}
				<Spinner />
			{/if}
		</div>
	</div>
</div>

<ViewModal {controller} />
