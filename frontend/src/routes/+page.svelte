<script lang="ts">
	import MyCasesView from '$lib/cases/MyCases.svelte';
	let { data } = $props();
</script>

<svelte:head><title>Mine sager</title></svelte:head>
<MyCasesView initial={data.initial} search={data.search} />
