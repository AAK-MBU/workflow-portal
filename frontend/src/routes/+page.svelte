<script lang="ts">
	/** Only shown when the user has no overview: "Min side" is otherwise the first overview. */
	import { page } from '$app/state';
	import RunModal from '$lib/cases/RunModal.svelte';
	import { goto } from '$app/navigation';

	const run = $derived(/^\d+$/.test(page.url.searchParams.get('run') ?? '') ? Number(page.url.searchParams.get('run')) : null);
</script>

<svelte:head><title>Min side</title></svelte:head>
<h1 class="mb-2 text-2xl font-bold">Min side</h1>
<p>Du har ingen oversigter endnu.</p>
{#if run !== null}
	<RunModal runId={run} onclose={() => void goto('/', { noScroll: true })} onchanged={() => {}} />
{/if}
