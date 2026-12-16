<!-- Field/group description; markdown only with ui:enableMarkdownInDescription (escaped, see core/markdown). -->
<script lang="ts">
	import { markdownToHtml } from '../core/markdown';

	interface Props {
		id: string;
		text: string;
		markdown?: boolean;
		class?: string;
	}
	let { id, text, markdown = false, class: cls = '' }: Props = $props();
</script>

{#if markdown}
	<div {id} class="pov-desc pov-md {cls}">{@html markdownToHtml(String(text))}</div>
{:else}
	<div {id} class="pov-desc {cls}">{String(text)}</div>
{/if}
