<script lang="ts">
	import '../app.css';
	import { page } from '$app/state';
	import Toasts from '$lib/Toasts.svelte';

	let { data, children } = $props();

	const path = $derived(page.url.pathname);
	const link = (active: boolean) =>
		`rounded-md px-2 py-1 ${active ? 'bg-gray-200 font-medium dark:bg-gray-800' : 'hover:bg-gray-100 dark:hover:bg-gray-900'}`;
</script>

<svelte:head><title>{data.me.site_title}</title></svelte:head>

<div class="min-h-screen px-4 py-4 dark:text-white">
	<header class="mb-6 flex flex-wrap items-center justify-between gap-3 border-b border-neutral-200 pb-3 dark:border-neutral-800">
		<nav class="flex flex-wrap items-center gap-2 text-sm" aria-label="Hovedmenu">
			<a href="/" class="mr-3 text-base font-semibold">{data.me.site_title}</a>
			{#each data.groups as group (group.id)}
				<a href={group.overviews?.length ? `/group/${group.id}/overview/${group.overviews[0].id}` : `/group/${group.id}`} class={link(path.startsWith(`/group/${group.id}`))} aria-current={path.startsWith(`/group/${group.id}`) ? 'page' : undefined}>{group.label}</a>
			{/each}
		</nav>
		<div class="flex items-center gap-3 text-sm">
			<span data-testid="user" title={data.me.roles.join(', ')}>{data.me.name ?? data.me.az_ident} <span class="text-neutral-500">({data.me.az_ident})</span></span>
			{#if data.me.is_admin}<a class="underline" href="/bff/admin/" data-sveltekit-reload>Admin</a>{/if}
			<a class="underline" href="/logout" data-sveltekit-reload>Log ud</a>
		</div>
	</header>
	<main>
		{@render children()}
	</main>
</div>

<Toasts />
