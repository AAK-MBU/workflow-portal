<script lang="ts">
	import type { CurrentStep } from './types';
	import { STEP_BG, progressDots } from './overview/status';
	let { current, status }: { current: CurrentStep; status: string } = $props();
	const dots = $derived(progressDots(current, status));
</script>

<span class="flex items-center gap-2">
	<span class="flex gap-1" aria-hidden="true">{#each dots as d, i (i)}<span class="{STEP_BG[d]} h-2.5 w-2.5 rounded-full"></span>{/each}</span>
	<span class="text-sm">{current ? `${current.index}/${current.total} · ${current.name}` : '–'}</span>
</span>
