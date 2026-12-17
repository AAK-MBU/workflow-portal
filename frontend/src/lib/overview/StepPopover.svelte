<script lang="ts">
	/**
	 * Step popup (K2): action_element title, description, error, buttons in the
	 * API's order with their style; finish/fail time and Genstart as in 1.0.
	 */
	import ActionButton from '$lib/actions/ActionButton.svelte';
	import { type ActionController } from '$lib/actions/controller.svelte';
	import Bell from '$lib/Icons/Bell.svelte';
	import Rerun from '$lib/Icons/Rerun.svelte';
	import Spinner from '$lib/ui/Spinner.svelte';
	import { postJson } from '$lib/api';
	import type { StepCell } from '$lib/types';
	import { STEP_BORDER, cellKind, fmtDateTime } from './status';

	let {
		step,
		controller,
		onRerun
	}: { step: StepCell; controller: ActionController; onRerun: () => void } = $props();

	const kind = $derived(cellKind(step));
	const outcome = $derived(step.outcome ?? null);
	const ae = $derived(step.action_element);
	let rerunState = $state<'idle' | 'posting' | 'done' | 'error'>('idle');

	async function rerun() {
		if (!step.rerun_url || rerunState === 'posting') return;
		rerunState = 'posting';
		try {
			await postJson(step.rerun_url, {});
			rerunState = 'done';
			onRerun();
		} catch {
			rerunState = 'error';
		}
	}
</script>

<div
	id={`popover-${step.id}`}
	class="step-information-popover anchor-position bg-transparent [&:popover-open]:flex flex-col items-center"
	style:position-anchor={`--anchor-${step.id}`}
	popover
>
	<div class="{STEP_BORDER[kind]} w-72 max-w-[30em] rounded-md border-2 bg-white p-4 text-left dark:bg-gray-900 dark:text-white">
		{#if rerunState === 'done'}
			<div class="flex items-center"><Rerun className="h-4 w-4 mr-2" /><div class="py-1 font-thin">Processen blev genstartet</div></div>
		{:else}
			<div class="py-1 font-bold">{ae?.title || step.name}</div>
			{#if ae?.description}<div class="py-1 font-thin">{ae.description}</div>{/if}
			{#if ae?.error}
				{#if ae.error.description}<div class="py-1">{ae.error.description}</div>{/if}
				{#if ae.error.type}<div class="py-1 font-thin">Fejlkode: {ae.error.type}</div>{/if}
			{:else if step.failure}
				{#if step.failure.message}<div class="py-1">{step.failure.message}</div>{/if}
				{#if step.failure.code}<div class="py-1 font-thin">Fejlkode: {step.failure.code}</div>{/if}
			{/if}
			{#if outcome}
				<div class="py-1">
					<div class="font-semibold">{outcome.label}</div>
					<div class="text-sm font-thin">{outcome.by ? `Af ${outcome.by}, ` : ''}{fmtDateTime(outcome.at ?? step.finished_at)}</div>
					{#if outcome.details?.length}
						<dl class="mt-1 text-sm">
							{#each outcome.details as d, i (i)}
								<div class="flex gap-2"><dt class="font-thin">{d.label}:</dt><dd>{d.value}</dd></div>
							{/each}
						</dl>
					{/if}
				</div>
			{:else if step.finished_at}
				<div class="py-1 text-sm font-thin">{kind === 'failed' ? 'Fejlede' : 'Afsluttet'} {fmtDateTime(step.finished_at)}</div>
			{:else if step.started_at}
				<div class="py-1 text-sm font-thin">Startet {fmtDateTime(step.started_at)}</div>
			{/if}

			{#if ae?.actions?.length}
				<!-- action_element.actions, in the API's order (K2.3) -->
				<div class="mt-3 flex flex-col gap-2">
					{#each ae.actions as action (action.ref)}
						<ActionButton
							{action}
							block
							loading={controller.pendingRef === action.ref}
							disabled={controller.busy}
							onpress={(a) => controller.press(a, 'popover')}
						/>
					{/each}
				</div>
			{/if}
			{#if kind === 'failed' && step.rerun_url}
				<button
					type="button"
					onclick={rerun}
					disabled={!step.can_rerun || rerunState === 'posting' || controller.busy}
					class="my-3 flex w-full cursor-pointer flex-row items-center justify-center gap-2 rounded-xs bg-violet-600 px-3 py-1 text-white hover:bg-violet-500 disabled:cursor-default disabled:bg-gray-300"
				>
					{#if rerunState === 'posting'}<Spinner />{/if}
					Genstart step
				</button>
			{/if}
			{#if rerunState === 'error'}
				<div class="flex max-w-[280px] items-center py-1 font-bold" role="alert"><Bell className="h-8 w-8 mr-2 shrink-0" />Der opstod en fejl, da processen skulle genstartes</div>
			{/if}
			{#if controller.popoverErrorRef && ae?.actions?.some((a) => a.ref === controller.popoverErrorRef)}
				<div class="flex max-w-[280px] items-center py-1 font-bold" role="alert"><Bell className="h-8 w-8 mr-2 shrink-0" />{controller.errorText}</div>
			{/if}
		{/if}
	</div>
</div>
