<script lang="ts">
	// B.2 button styles; spinner while this button's call is pending (K3.4).
	import Spinner from '$lib/ui/Spinner.svelte';
	import type { Action } from '$lib/types';

	let {
		action,
		loading = false,
		disabled = false,
		block = false,
		onpress
	}: { action: Action; loading?: boolean; disabled?: boolean; block?: boolean; onpress: (a: Action) => void } = $props();

	const BASE =
		'inline-flex items-center justify-center gap-2 rounded-[7px] border px-3 py-2 text-[0.86rem] font-semibold cursor-pointer disabled:cursor-default disabled:opacity-60';
	const STYLES: Record<string, string> = {
		primary: `${BASE} border-transparent bg-[#7C3AED] text-white hover:bg-[#6D28D9] disabled:hover:bg-[#7C3AED]`,
		secondary: `${BASE} border-[#3A4560] bg-transparent text-[#3A4560] hover:border-[#8E97AD] disabled:hover:border-[#3A4560] dark:border-[#8E97AD] dark:text-[#E6E9F2] dark:hover:border-[#E6E9F2] dark:disabled:hover:border-[#8E97AD]`
	};
</script>

<button
	type="button"
	class="{STYLES[action.style ?? 'secondary'] ?? STYLES.secondary} {block ? 'w-full' : ''}"
	disabled={disabled || loading}
	aria-busy={loading ? 'true' : undefined}
	onclick={() => onpress(action)}
>
	{#if loading}<Spinner />{/if}
	{action.label}
</button>
