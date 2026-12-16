<script lang="ts">
	/**
	 * Tilpas filter (K1.10–K1.11): sections from config; changes apply only on
	 * the primary button, which shows the result count of the draft.
	 */
	import type { FilterSection } from '$lib/types';
	import { PERIOD_LABELS, STATUS_LABELS, type Draft, type PeriodField } from './state';

	let {
		title,
		sections,
		initial,
		previewCount,
		onpreview,
		onapply,
		onclose
	}: {
		title: string;
		sections: FilterSection[];
		initial: Draft;
		previewCount: number | null;
		onpreview: (d: Draft) => void;
		onapply: (d: Draft) => void;
		onclose: () => void;
	} = $props();

	// The panel edits its own copy; nothing changes until "Vis".
	// svelte-ignore state_referenced_locally
	let runStatus = $state<string[]>([...initial.runStatus]);
	// svelte-ignore state_referenced_locally
	let field = $state<PeriodField>(initial.period?.field ?? 'created');
	// svelte-ignore state_referenced_locally
	let from = $state(initial.period?.from ?? '');
	// svelte-ignore state_referenced_locally
	let to = $state(initial.period?.to ?? '');

	const draft = $derived<Draft>({
		runStatus: [...runStatus],
		period: from || to ? { field, from: from || undefined, to: to || undefined } : null
	});
	const selectedCount = $derived((runStatus.length ? 1 : 0) + (from || to ? 1 : 0));

	let timer: ReturnType<typeof setTimeout> | undefined;
	$effect(() => {
		const d = draft;
		clearTimeout(timer);
		timer = setTimeout(() => onpreview(d), 250);
		return () => clearTimeout(timer);
	});

	function toggle(s: string) {
		runStatus = runStatus.includes(s) ? runStatus.filter((x) => x !== s) : [...runStatus, s];
	}
	function reset() {
		runStatus = [];
		from = '';
		to = '';
	}
	const pill = (on: boolean) =>
		`cursor-pointer rounded-full border px-3 py-1 text-sm ${on ? 'border-violet-600 bg-violet-600 text-white' : 'border-neutral-300 dark:border-neutral-700 hover:bg-gray-100 dark:hover:bg-gray-800'}`;
</script>

<div
	id="tilpas-filter"
	role="dialog"
	aria-labelledby="tf-title"
	class="absolute right-0 top-full z-30 mt-2 w-[min(40rem,calc(100vw-2rem))] rounded-md border border-neutral-300 bg-white shadow-xl dark:border-neutral-700 dark:bg-gray-900 dark:text-white"
>
	<div class="flex items-start justify-between border-b border-neutral-200 p-4 dark:border-neutral-700">
		<div>
			<h3 id="tf-title" class="font-semibold">{title}</h3>
			<p class="text-sm text-neutral-600 dark:text-neutral-400">Filtrene lægges sammen med hurtigfilteret, dropdowns og søgningen.</p>
		</div>
		<button type="button" class="cursor-pointer rounded p-1 hover:bg-gray-100 dark:hover:bg-gray-800" aria-label="Luk" onclick={onclose}>✕</button>
	</div>
	<div class="divide-y divide-neutral-200 dark:divide-neutral-700">
		{#each sections as section, i (i)}
			<section class="grid gap-3 p-4 sm:grid-cols-[12rem_1fr]">
				{#if section.type === 'status'}
					<div>
						<h4 class="font-medium">{section.title ?? 'Status'}</h4>
						<p class="text-sm text-neutral-600 dark:text-neutral-400">{section.description ?? 'Kørslens status. Vælg en eller flere.'}</p>
						{#if runStatus.length}<button type="button" class="cursor-pointer text-sm text-violet-700 underline dark:text-violet-300" onclick={() => (runStatus = [])}>Ryd</button>{/if}
					</div>
					<div class="flex flex-wrap gap-2" role="group" aria-label="Status">
						{#each section.options as s (s)}
							<button type="button" class={pill(runStatus.includes(s))} aria-pressed={runStatus.includes(s)} onclick={() => toggle(s)}>{STATUS_LABELS[s] ?? s}</button>
						{/each}
					</div>
				{:else}
					<div>
						<h4 class="font-medium">{section.title ?? 'Periode'}</h4>
						<p class="text-sm text-neutral-600 dark:text-neutral-400">{section.description ?? 'Begge datoer er med.'}</p>
						{#if from || to}<button type="button" class="cursor-pointer text-sm text-violet-700 underline dark:text-violet-300" onclick={() => { from = ''; to = ''; }}>Ryd</button>{/if}
					</div>
					<div class="grid gap-3">
						<div class="flex flex-wrap gap-2" role="group" aria-label="Dato for">
							{#each section.fields as f (f)}
								<button type="button" class={pill(field === f)} aria-pressed={field === f} onclick={() => (field = f)}>{PERIOD_LABELS[f]}</button>
							{/each}
						</div>
						<div class="flex flex-wrap gap-3">
							<label class="grid gap-1 text-sm">Fra og med<input type="date" bind:value={from} class="rounded-md border border-neutral-300 bg-white px-2 py-1 dark:border-neutral-700 dark:bg-gray-950" /></label>
							<label class="grid gap-1 text-sm">Til og med<input type="date" bind:value={to} class="rounded-md border border-neutral-300 bg-white px-2 py-1 dark:border-neutral-700 dark:bg-gray-950" /></label>
						</div>
					</div>
				{/if}
			</section>
		{/each}
	</div>
	<div class="flex flex-wrap items-center justify-between gap-3 border-t border-neutral-200 p-4 dark:border-neutral-700">
		<span class="text-sm text-neutral-600 dark:text-neutral-400">{selectedCount === 1 ? '1 filter valgt' : `${selectedCount} filtre valgt`}</span>
		<div class="flex gap-2">
			<button type="button" class="cursor-pointer rounded-md border border-neutral-400 px-3 py-1.5 text-sm" onclick={reset}>Nulstil</button>
			<button type="button" class="cursor-pointer rounded-md bg-violet-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-violet-700" onclick={() => onapply(draft)}>
				{previewCount === null ? 'Vis sager' : `Vis ${previewCount} ${previewCount === 1 ? 'sag' : 'sager'}`}
			</button>
		</div>
	</div>
</div>
