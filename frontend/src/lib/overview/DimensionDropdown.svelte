<script lang="ts">
	// Workflow / Enhed dropdown: several choices, count per option, optional search.
	import type { FacetOption } from '$lib/types';

	let {
		label,
		options,
		selected,
		searchable = false,
		disabled = false,
		hint = null,
		onchange,
		onopen
	}: {
		label: string;
		options: FacetOption[];
		selected: string[];
		searchable?: boolean;
		disabled?: boolean;
		hint?: string | null;
		onchange: (values: string[]) => void;
		onopen?: () => void;
	} = $props();

	let open = $state(false);
	let query = $state('');
	const id = `dd-${Math.random().toString(36).slice(2, 8)}`;

	const shown = $derived(
		options.filter((o) => !query.trim() || o.label.toLowerCase().includes(query.trim().toLowerCase()))
	);
	const buttonText = $derived(
		selected.length === 0
			? `${label}: alle`
			: selected.length === 1
				? `${label}: ${options.find((o) => o.value === selected[0])?.label ?? selected[0]}`
				: `${label}: ${selected.length} valgt`
	);

	function toggle(v: string) {
		onchange(selected.includes(v) ? selected.filter((x) => x !== v) : [...selected, v]);
	}
	function onWindowClick(e: MouseEvent) {
		if (open && !(e.target as Element)?.closest?.(`[data-dd="${id}"]`)) open = false;
	}
</script>

<svelte:window onclick={onWindowClick} onkeydown={(e) => e.key === 'Escape' && (open = false)} />

<div class="relative" data-dd={id}>
	<button
		type="button"
		class="dd-btn flex cursor-pointer items-center gap-2 rounded-md border border-neutral-300 px-3 py-1.5 text-sm hover:bg-gray-100 disabled:cursor-default disabled:opacity-60 dark:border-neutral-700 dark:hover:bg-gray-800"
		aria-expanded={open}
		aria-controls={id}
		{disabled}
		onclick={() => {
			open = !open;
			if (open) onopen?.();
		}}
	>
		<span>{buttonText}</span>
		<svg class="h-3 w-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" /></svg>
	</button>
	{#if open}
		<div {id} role="dialog" aria-label="Vælg {label}" class="absolute left-0 top-full z-30 mt-1 w-72 rounded-md border border-neutral-300 bg-white p-2 shadow-lg dark:border-neutral-700 dark:bg-gray-900 dark:text-white">
			<div class="mb-1 flex items-center justify-between gap-2">
				{#if searchable}
					<label class="sr-only" for="{id}-q">Find {label.toLowerCase()}</label>
					<input id="{id}-q" type="search" bind:value={query} placeholder="Find {label.toLowerCase()}" class="w-full rounded-md border border-neutral-300 bg-white px-2 py-1 text-sm dark:border-neutral-700 dark:bg-gray-950" />
				{:else if hint}
					<span class="text-xs text-neutral-500">{hint}</span>
				{/if}
				{#if selected.length}<button type="button" class="cursor-pointer whitespace-nowrap text-sm text-violet-700 underline dark:text-violet-300" onclick={() => onchange([])}>Ryd</button>{/if}
			</div>
			<div class="max-h-72 overflow-y-auto" role="group" aria-label={label}>
				{#each shown as o (o.value)}
					{@const on = selected.includes(o.value)}
					<button type="button" class="dd-item flex w-full cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-left text-sm hover:bg-gray-100 dark:hover:bg-gray-800" aria-pressed={on} onclick={() => toggle(o.value)}>
						<span class="flex h-4 w-4 items-center justify-center rounded border {on ? 'border-violet-600 bg-violet-600 text-white' : 'border-neutral-400'}" aria-hidden="true">{on ? '✓' : ''}</span>
						<span class="flex-1">{o.label}</span>
						<span class="text-xs tabular-nums text-neutral-500">{o.count}</span>
					</button>
				{:else}
					<p class="px-2 py-1.5 text-sm text-neutral-500">Ingen valg matcher.</p>
				{/each}
			</div>
		</div>
	{/if}
</div>
