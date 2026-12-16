<!-- extraErrors.<path>.__errors, shown as sent by the API (K5.5). -->
<script lang="ts">
	interface Props {
		id: string;
		errors: string[];
	}
	let { id, errors }: Props = $props();
</script>

{#if errors.length}
	<div {id} class="pov-error">
		{#each errors as msg, i (i)}
			<p>
				<svg class="pov-error__icon" width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"
					><circle cx="8" cy="8" r="6.5" /><path d="M5.8 5.8l4.4 4.4M10.2 5.8l-4.4 4.4" stroke-linecap="round" /></svg
				>{msg}
			</p>
		{/each}
	</div>
{/if}
