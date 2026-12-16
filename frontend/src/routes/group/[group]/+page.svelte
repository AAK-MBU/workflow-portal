<script lang="ts">
	import GroupHeader from '$lib/GroupHeader.svelte';
	let { data } = $props();
</script>

<svelte:head><title>{data.group.label}</title></svelte:head>
<GroupHeader group={data.group} />
<p class="dark:text-gray-300">Vælg en oversigt.</p>
