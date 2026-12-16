<script lang="ts">
	import { page } from '$app/state';
</script>

<div class="mx-auto max-w-xl py-10 dark:text-white">
	{#if page.status === 404}
		<h1 class="mb-2 text-2xl font-bold">Ikke fundet</h1>
		<p>Siden eller sagen findes ikke, eller du har ikke adgang til den.</p>
	{:else if page.status === 403}
		<h1 class="mb-2 text-2xl font-bold">Ingen adgang</h1>
		<p>{page.error?.message}</p>
	{:else}
		<h1 class="mb-2 text-2xl font-bold">Der opstod en fejl</h1>
		<p>{page.error?.message} ({page.status})</p>
	{/if}
	<p class="mt-4"><a class="underline" href="/">Til Mine sager</a></p>
</div>
