<script lang="ts">
	import type { ActionController } from '$lib/actions/controller.svelte';
	import type { StepCell } from '$lib/types';
	import StepButton from './StepButton.svelte';
	import { fmtDateTime, stepKind } from './status';

	let {
		step,
		columnName,
		timeField = null,
		controller,
		onRerun
	}: {
		step: StepCell | null;
		columnName: string;
		timeField?: 'started_at' | 'finished_at' | null;
		controller: ActionController;
		onRerun: () => void;
	} = $props();

	const kind = $derived(step ? stepKind(step.status) : 'pending');
</script>

<td class="step relative px-1 py-3 text-center {kind}">
	{#if step}
		<StepButton {step} {columnName} {controller} {onRerun} />
		{#if timeField}
			<div class="mt-1 text-xs text-neutral-600 dark:text-neutral-400">{step[timeField] ? fmtDateTime(step[timeField]) : '–'}</div>
		{/if}
	{:else}
		<span class="text-neutral-400">–</span>
	{/if}
</td>
