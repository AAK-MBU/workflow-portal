<script lang="ts">
	/**
	 * Metadata cell with the copy icon (K1.7): shown on row hover, keyboard
	 * focus and always on devices without hover. The full value is fetched
	 * via raw_value_url; the icon briefly becomes a check mark.
	 */
	import { bffJson } from '$lib/api';
	import CopyValue from '$lib/Icons/CopyValue.svelte';
	import CheckMark from '$lib/Icons/CheckMark.svelte';
	import type { MetaCell } from '$lib/types';

	let { cell, label, sticky = false, href }: { cell: MetaCell; label: string; sticky?: boolean; href?: string } = $props();

	let copyState = $state<'idle' | 'copied' | 'error'>('idle');
	let timer: ReturnType<typeof setTimeout> | undefined;

	const display = $derived(cell.value === null || cell.value === undefined || cell.value === '' ? '–' : String(cell.value));

	async function copy() {
		if (!cell.raw_value_url) return;
		clearTimeout(timer);
		try {
			const { value } = await bffJson<{ value: unknown }>(cell.raw_value_url);
			await navigator.clipboard.writeText(value === null || value === undefined ? '' : String(value));
			copyState = 'copied';
		} catch {
			copyState = 'error';
		}
		timer = setTimeout(() => (copyState = 'idle'), 2000);
	}

	$effect(() => () => clearTimeout(timer));
</script>

<td class="meta whitespace-nowrap px-3 py-3 text-sm dark:text-gray-300 {sticky ? 'sticky-col' : ''}">
	<div class="flex items-center gap-1.5">
		{#if href}<a class="font-medium text-violet-700 underline dark:text-violet-300" {href}>{display}</a>{:else}<span>{display}</span>{/if}
		{#if cell.raw_value_url}
			<button
				type="button"
				class="copy-btn cursor-pointer rounded-full p-1 {copyState === 'copied' ? 'is-copied bg-green-700' : 'bg-violet-600 hover:bg-violet-500'}"
				aria-label="Kopiér {label}"
				title="Kopiér {label}"
				onclick={copy}
			>
				{#if copyState === 'copied'}<CheckMark className="h-3.5 w-3.5 text-white" />{:else}<CopyValue className="h-3.5 w-3.5 text-white" />{/if}
			</button>
		{/if}
	</div>
	{#if copyState === 'error'}
		<div class="text-xs font-bold text-rose-700 dark:text-rose-400" role="alert">Kopiering fejlede. Prøv igen</div>
	{/if}
</td>
