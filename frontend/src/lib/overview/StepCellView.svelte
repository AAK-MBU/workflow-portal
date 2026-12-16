<script lang="ts">
	import type { ActionController } from '$lib/actions/controller.svelte';
	import { sanitizeSvg } from '$lib/svg';
	import type { StepCell } from '$lib/types';
	import CheckMark from '$lib/Icons/CheckMark.svelte';
	import Clock from '$lib/Icons/Clock.svelte';
	import Close from '$lib/Icons/Close.svelte';
	import StepPopover from './StepPopover.svelte';
	import { STEP_BG, STEP_LABELS, fmtDateTime, stepKind } from './status';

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
	const icon = $derived(step ? sanitizeSvg(step.icon) : null);
</script>

<td class="step relative px-1 py-3 text-center {kind}">
	{#if step}
		<!-- popup on every step, also pending ones (K2.1) -->
		<button
			type="button"
			class="cursor-pointer"
			popovertarget={`popover-${step.id}`}
			style:anchor-name={`--anchor-${step.id}`}
			aria-label="{columnName}: {STEP_LABELS[kind]}"
			title="{columnName}: {STEP_LABELS[kind]}"
		>
			<span class="{STEP_BG[kind]} mx-auto flex h-8 w-8 items-center justify-center rounded-full text-white transition-colors motion-reduce:transition-none">
				{#if icon}
					<span class="flex [&>svg]:h-4 [&>svg]:w-4 {kind === 'running' ? 'animate-spin motion-reduce:animate-none' : ''}">{@html icon}</span>
				{:else if kind === 'success'}
					<CheckMark />
				{:else if kind === 'failed'}
					<Close />
				{:else}
					<Clock />
				{/if}
			</span>
		</button>
		{#if timeField}
			<div class="mt-1 text-xs text-neutral-600 dark:text-neutral-400">{step[timeField] ? fmtDateTime(step[timeField]) : '–'}</div>
		{/if}
		<StepPopover {step} {controller} {onRerun} />
	{:else}
		<span class="text-neutral-400">–</span>
	{/if}
</td>
