<script lang="ts">
	/** The step circle and its popup. */
	import type { ActionController } from '$lib/actions/controller.svelte';
	import { sanitizeSvg } from '$lib/svg';
	import type { StepCell } from '$lib/types';
	import CheckMark from '$lib/Icons/CheckMark.svelte';
	import Clock from '$lib/Icons/Clock.svelte';
	import Close from '$lib/Icons/Close.svelte';
	import StepPopover from './StepPopover.svelte';
	import { STEP_BG, cellKind, stepLabel } from './status';

	let {
		step,
		columnName,
		controller,
		onRerun
	}: { step: StepCell; columnName: string; controller: ActionController; onRerun: () => void } = $props();

	const kind = $derived(cellKind(step));
	const label = $derived(stepLabel(step));
	const icon = $derived(sanitizeSvg(step.icon));
</script>

<!-- popup on every step, also pending ones (K2.1) -->
<button
	type="button"
	class="cursor-pointer"
	popovertarget={`popover-${step.id}`}
	style:anchor-name={`--anchor-${step.id}`}
	aria-label="{columnName}: {label}"
	title="{columnName}: {label}"
>
	<span class="{STEP_BG[kind]} mx-auto flex h-8 w-8 items-center justify-center rounded-full text-white transition-colors motion-reduce:transition-none">
		{#if icon}
			<span class="flex [&>svg]:h-4 [&>svg]:w-4 {kind === 'running' ? 'animate-spin motion-reduce:animate-none' : ''}">{@html icon}</span>
		{:else if kind === 'success'}
			<CheckMark />
		{:else if kind === 'failed' || kind === 'rejected'}
			<Close />
		{:else}
			<Clock />
		{/if}
	</span>
</button>
<StepPopover {step} {controller} {onRerun} />
