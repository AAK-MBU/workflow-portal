<script lang="ts">
	import { dismissToast, toasts } from '$lib/toast.svelte';
	import Rerun from '$lib/Icons/Rerun.svelte';
</script>

<div class="pointer-events-none fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 flex-col items-center gap-2" aria-live="polite">
	{#each toasts.items as t (t.id)}
		<div
			class="pointer-events-auto rounded-md border-2 bg-white p-4 shadow-lg dark:bg-gray-900 dark:text-white {t.tone === 'error'
				? 'border-rose-700'
				: 'border-violet-600'}"
			role="status"
		>
			<div class="flex items-center gap-3">
				<Rerun className="h-4 w-4" />
				<div class="py-1 font-thin">{t.message}</div>
				{#if t.link}
					<a href={t.link} target="_blank" rel="noopener noreferrer" class="py-1 font-medium text-violet-600 underline dark:text-violet-300">Åbn siden</a>
				{/if}
				<button type="button" class="ml-2 cursor-pointer text-sm" aria-label="Luk besked" onclick={() => dismissToast(t.id)}>✕</button>
			</div>
		</div>
	{/each}
</div>
