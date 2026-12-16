<script lang="ts">
	import LeftArrow from '$lib/Icons/LeftArrow.svelte';
	import RightArrow from '$lib/Icons/RightArrow.svelte';

	let { total, size, page, onpage }: { total: number; size: number; page: number; onpage: (p: number) => void } = $props();

	const pages = $derived(Math.max(1, Math.ceil(total / Math.max(1, size))));
	// At most 7 buttons: first, last and a window around the current page.
	const buttons = $derived.by(() => {
		const out: (number | null)[] = [];
		for (let p = 1; p <= pages; p++) {
			if (p === 1 || p === pages || Math.abs(p - page) <= 2) out.push(p);
			else if (out[out.length - 1] !== null) out.push(null);
		}
		return out;
	});
	const btn =
		'flex h-8 min-w-8 cursor-pointer items-center justify-center rounded-md px-1 text-gray-800 hover:bg-violet-300 disabled:cursor-default disabled:text-gray-300 hover:disabled:bg-transparent dark:text-gray-300 dark:hover:bg-violet-600 dark:disabled:text-gray-700';
</script>

{#if total > 0}
	<nav class="flex flex-wrap items-center justify-between gap-2 border-t border-neutral-400 px-4 py-3 dark:border-neutral-700" aria-label="Sider">
		<span class="text-sm dark:text-gray-300">Viser {size * (page - 1) + 1}–{Math.min(size * page, total)} af {total}</span>
		<div class="flex items-center gap-1">
			<button type="button" class={btn} disabled={page <= 1} aria-label="Gå til forrige side" onclick={() => onpage(page - 1)}><LeftArrow /></button>
			{#each buttons as p, i (i)}
				{#if p === null}
					<span class="px-1 text-neutral-500">…</span>
				{:else}
					<button type="button" class="{btn} {p === page ? 'bg-violet-600 text-white hover:bg-violet-600 dark:text-white' : ''}" aria-current={p === page ? 'page' : undefined} aria-label="Gå til side {p}" onclick={() => onpage(p)}>{p}</button>
				{/if}
			{/each}
			<button type="button" class={btn} disabled={page >= pages} aria-label="Gå til næste side" onclick={() => onpage(page + 1)}><RightArrow /></button>
		</div>
	</nav>
{/if}
