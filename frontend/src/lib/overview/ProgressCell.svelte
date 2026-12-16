<script lang="ts">
	// Forløb (several workflow types): a dot per step + "i/n · current step".
	import type { Row } from '$lib/types';
	import { STEP_BG, STEP_LABELS, progressDots } from './status';

	let { row }: { row: Row } = $props();
	const dots = $derived(progressDots(row.current_step, row.status));
	const text = $derived(row.current_step ? `${row.current_step.index}/${row.current_step.total} · ${row.current_step.name}` : '–');
	const label = $derived(
		row.current_step ? `Step ${row.current_step.index} af ${row.current_step.total}: ${row.current_step.name}, ${STEP_LABELS[dots[row.current_step.index - 1] ?? 'pending']}` : 'Intet forløb'
	);
</script>

<td class="px-3 py-3 text-sm dark:text-gray-300">
	<div class="flex items-center gap-2">
		<span class="flex gap-1" role="img" aria-label={label} title={label}>
			{#each dots as dot, i (i)}<span class="{STEP_BG[dot]} h-2.5 w-2.5 rounded-full"></span>{/each}
		</span>
		<span class="whitespace-nowrap">{text}</span>
	</div>
</td>
