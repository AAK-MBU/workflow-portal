<script lang="ts">
	import GroupHeader from '$lib/GroupHeader.svelte';
	import Overview from '$lib/overview/Overview.svelte';

	let { data } = $props();
</script>

<svelte:head><title>{data.config.title} – {data.config.group.label}</title></svelte:head>

<GroupHeader group={data.config.group} activeId={data.config.overview.id} />

{#if !data.config.overview.published}
	<div class="mb-4 rounded-md bg-orange-800 p-3 text-orange-50">
		Oversigten er ikke publiceret. <a class="underline" href="/bff/admin/process-overview/edit/{data.config.overview.id}" data-sveltekit-reload>Redigér oversigten</a>.
	</div>
{/if}

{#key data.config.overview.id}
	<Overview config={data.config} search={data.search} />
{/key}
