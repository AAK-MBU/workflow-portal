<script lang="ts">
	/**
	 * Procesoverblik 2.0 overview (K1): toolbar (quick filters with counts,
	 * "Fejlet i", Workflow/Enhed dropdowns, search, Tilpas filter, chips),
	 * table with header sorting, pagination, step popup and views (K2–K4).
	 * All configuration arrives as props from the page's load (R6).
	 */
	import { goto, replaceState } from '$app/navigation';
	import { page } from '$app/state';
	import { postJson, errorMessage, BffError } from '$lib/api';
	import { ActionController } from '$lib/actions/controller.svelte';
	import ViewModal from '$lib/actions/ViewModal.svelte';
	import RunModal from '$lib/cases/RunModal.svelte';
	import { closePopovers } from '$lib/actions/popovers';
	import ErrorBanner from '$lib/ErrorBanner.svelte';
	import type { DataPage, FacetOption, OverviewConfig } from '$lib/types';
	import DimensionDropdown from './DimensionDropdown.svelte';
	import FilterPanel from './FilterPanel.svelte';
	import OverviewTable from './OverviewTable.svelte';
	import Pagination from './Pagination.svelte';
	import { TONE_DOT } from './status';
	import {
		activeCustomCount,
		applyDraft,
		chips,
		clearAll,
		hasFilters,
		parseUrl,
		removeChip,
		selectQuick,
		setMeta,
		setProcesses,
		setSearch,
		toBody,
		toUrl,
		type Draft,
		type UiState
	} from './state';

	let { config, search: initialSearch }: { config: OverviewConfig; search: string } = $props();

	// svelte-ignore state_referenced_locally
	const dims = config.dimension_filters.filter((d) => d.type === 'meta' && d.data).map((d) => d.data as string);
	// svelte-ignore state_referenced_locally
	let ui = $state<UiState>(parseUrl(new URLSearchParams(initialSearch), dims));
	let searchInput = $state('');
	// The run view has its own address (?run=<id>), so it can be linked to and Back closes it.
	const openRun = $derived(/^\d+$/.test(page.url.searchParams.get('run') ?? '') ? Number(page.url.searchParams.get('run')) : null);
	function showRun(id: number | null) {
		const url = new URL(window.location.href);
		if (id === null) url.searchParams.delete('run');
		else url.searchParams.set('run', String(id));
		void goto(url, { noScroll: true, keepFocus: true, replaceState: id === null });
	}
	let data = $state<DataPage | null>(null);
	let loading = $state(true);
	let error = $state<string | null>(null);
	let counts = $state<Record<string, number>>({});
	let facets = $state<Record<string, FacetOption[]>>({});
	let panelOpen = $state(false);
	let previewCount = $state<number | null>(null);
	let reloadTick = $state(0);

	const minSearch = $derived(config.search?.minimum_search_query_length ?? null);
	const locked = $derived(config.locked);
	const processDim = $derived(config.dimension_filters.find((d) => d.type === 'process') ?? null);
	const metaDims = $derived(config.dimension_filters.filter((d) => d.type === 'meta' && d.data));
	const activeQuick = $derived(config.quick_filters.find((q) => q.index === ui.quick) ?? null);
	const single = $derived(data ? data.mode === 'steps' : config.process_count === 1);
	const stepLabels = $derived(Object.fromEntries((data?.columns.steps ?? []).map((s) => [String(s.step_id), s.name])));
	const processLabels = $derived(Object.fromEntries((facets['process_id'] ?? []).map((o) => [o.value, o.label])));
	const dimLabels = $derived(Object.fromEntries(metaDims.map((d) => [d.data as string, d.label])));
	const chipList = $derived(chips(ui, { quickFilters: config.quick_filters, processLabels, dimLabels, stepLabels }));
	const filtered = $derived(hasFilters(ui));
	const customCount = $derived(activeCustomCount(ui));

	const controller = new ActionController(
		() => config.urls.actions,
		() => reload(),
		closePopovers
	);

	function update(next: UiState) {
		ui = next;
	}

	function reload() {
		reloadTick++;
	}

	// URL state (K1.15); never the search text (R9).
	$effect(() => {
		const url = toUrl(ui, new URL(window.location.href), dims);
		if (url.href === window.location.href) return;
		try {
			replaceState(url, {});
		} catch {
			history.replaceState(history.state, '', url);
		}
	});

	// Search: minimum length + 300 ms debounce (K1.13).
	let searchTimer: ReturnType<typeof setTimeout> | undefined;
	function onSearchInput(value: string) {
		searchInput = value;
		clearTimeout(searchTimer);
		searchTimer = setTimeout(() => {
			const q = value.trim();
			const effective = minSearch !== null && q.length >= minSearch ? q : '';
			if (effective !== ui.q.trim()) update(setSearch(ui, effective));
		}, 300);
	}

	// Data. Responses to superseded requests are dropped.
	let dataSeq = 0;
	const dataKey = $derived(JSON.stringify(toBody(ui, minSearch)));
	$effect(() => {
		const body = JSON.parse(dataKey);
		void reloadTick;
		const seq = ++dataSeq;
		loading = true;
		postJson<DataPage>(config.urls.data, body)
			.then((page) => {
				if (seq !== dataSeq) return;
				data = page;
				error = null;
				// A page past the end (e.g. after filtering elsewhere): go to the last one.
				if (page.total > 0 && page.rows.length === 0 && ui.page > 1) update({ ...ui, page: Math.max(1, page.pages) });
			})
			.catch((e) => {
				if (seq !== dataSeq) return;
				// K1.16: keep the last good data, show the banner.
				error = errorMessage(e);
				if (!(e instanceof BffError)) console.error(e);
			})
			.finally(() => {
				if (seq === dataSeq) loading = false;
			});
	});

	// Counts for quick filters (K1.8); paging and sorting do not change them.
	let countSeq = 0;
	const countKey = $derived.by(() => {
		const b = JSON.parse(dataKey);
		delete b.page;
		delete b.order_by;
		delete b.sort_direction;
		return JSON.stringify(b);
	});
	$effect(() => {
		const body = JSON.parse(countKey);
		void reloadTick;
		const seq = ++countSeq;
		postJson<{ counts: Record<string, number> }>(config.urls.counts, body)
			.then((r) => {
				if (seq === countSeq) counts = r.counts;
			})
			.catch(() => {
				if (seq === countSeq) counts = {};
			});
	});

	// Dropdown options with counts (facets), each with the other filters applied.
	let facetSeq: Record<string, number> = {};
	function loadFacets(field: string) {
		const seq = (facetSeq[field] = (facetSeq[field] ?? 0) + 1);
		postJson<{ options: FacetOption[] }>(config.urls.facets, { field, state: JSON.parse(countKey) })
			.then((r) => {
				if (facetSeq[field] === seq) facets = { ...facets, [field]: r.options };
			})
			.catch(() => {});
	}
	$effect(() => {
		void countKey;
		if (locked) return;
		if (processDim) loadFacets('process_id');
		for (const d of metaDims) loadFacets(d.data as string);
	});

	let lastDraft: Draft | null = null;
	$effect(() => {
		void countKey;
		if (panelOpen && lastDraft) preview(lastDraft);
	});

	function preview(d: Draft) {
		lastDraft = d;
		const next = applyDraft(ui, d, config.quick_filters);
		const body = toBody(next, minSearch);
		delete body.page;
		postJson<{ counts: Record<string, number> }>(config.urls.counts, body)
			.then((r) => (previewCount = r.counts.current ?? null))
			.catch(() => (previewCount = null));
	}

	function count(name: string): string {
		const n = counts[name];
		return typeof n === 'number' ? String(n) : '…';
	}

	function onClearAll() {
		searchInput = '';
		update(clearAll(ui));
	}

	const qfClass = (pressed: boolean) =>
		`qf flex cursor-pointer items-center gap-2 rounded-full border px-3 py-1 text-sm disabled:cursor-default disabled:opacity-60 ${
			pressed
				? 'border-violet-600 bg-violet-600 text-white'
				: 'border-neutral-300 hover:bg-gray-100 dark:border-neutral-700 dark:hover:bg-gray-800'
		}`;
</script>

<section aria-label="Procesoverblik" class="rounded-md border border-neutral-300 dark:border-neutral-800 dark:text-white">
	<h2 class="sr-only">{config.title}</h2>
	<!-- Toolbar first, no header (K1.1) -->
	<div class="grid gap-3 border-b border-neutral-300 p-3 dark:border-neutral-800">
		<div class="flex flex-wrap items-center justify-between gap-3">
			<div class="flex flex-wrap items-center gap-2" role="group" aria-label="Hurtigfiltre">
				<button type="button" class={qfClass(ui.quick === null)} aria-pressed={ui.quick === null} onclick={() => update(selectQuick(ui, null))}>
					<span>Alle</span><span class="text-xs tabular-nums opacity-80">{count('all')}</span>
				</button>
				{#each config.quick_filters as qf (qf.index)}
					<button type="button" class={qfClass(ui.quick === qf.index)} aria-pressed={ui.quick === qf.index} disabled={locked} onclick={() => update(selectQuick(ui, qf))}>
						<span class="h-2 w-2 rounded-full {TONE_DOT[qf.tone] ?? TONE_DOT.neutral}" aria-hidden="true"></span>
						<span>{qf.label}</span><span class="text-xs tabular-nums opacity-80">{count(`q${qf.index}`)}</span>
					</button>
				{/each}
				{#if activeQuick?.is_failed && config.filter?.failed_at}
					{#if single}
						<label class="flex items-center gap-2 text-sm">
							<span>Fejlet i</span>
							<select
								class="rounded-md border border-neutral-300 bg-white px-2 py-1 dark:border-neutral-700 dark:bg-gray-950"
								value={ui.failedAt ?? ''}
								onchange={(e) => update({ ...ui, failedAt: (e.currentTarget as HTMLSelectElement).value || null, page: 1 })}
							>
								<option value="">Alle steps</option>
								{#each data?.columns.steps ?? [] as s (s.step_id)}<option value={String(s.step_id)}>{s.name}</option>{/each}
							</select>
						</label>
					{:else}
						<span class="text-sm text-neutral-600 dark:text-neutral-400">Vælg én workflowtype for at se, hvilket step der fejlede.</span>
					{/if}
				{/if}
			</div>
			{#if config.filter && !locked}
				<div class="relative">
					<button
						type="button"
						class="flex cursor-pointer items-center gap-2 rounded-md border border-neutral-300 px-3 py-1.5 text-sm hover:bg-gray-100 dark:border-neutral-700 dark:hover:bg-gray-800"
						aria-expanded={panelOpen}
						aria-controls="tilpas-filter"
						onclick={() => {
							panelOpen = !panelOpen;
							previewCount = null;
						}}
					>
						<span>{config.filter.title}</span>
						{#if customCount}<span class="rounded-full bg-violet-600 px-1.5 text-xs text-white">{customCount}</span>{/if}
					</button>
					{#if panelOpen}
						<FilterPanel
							title={config.filter.title}
							sections={config.filter.sections}
							initial={{ runStatus: ui.runStatus, period: ui.period }}
							{previewCount}
							onpreview={preview}
							onapply={(d) => {
								panelOpen = false;
								lastDraft = null;
								update(applyDraft(ui, d, config.quick_filters));
							}}
							onclose={() => {
								panelOpen = false;
								lastDraft = null;
							}}
						/>
					{/if}
				</div>
			{/if}
		</div>

		{#if !locked && (processDim || metaDims.length || config.search)}
			<div class="flex flex-wrap items-center gap-2">
				{#if processDim}
					<DimensionDropdown
						label={processDim.label}
						options={facets['process_id'] ?? []}
						selected={ui.processes.map(String)}
						hint="Step-kolonnerne vises, når én type er valgt."
						onchange={(v) => update(setProcesses(ui, v.map(Number)))}
						onopen={() => loadFacets('process_id')}
					/>
				{/if}
				{#each metaDims as d (d.data)}
					<DimensionDropdown
						label={d.label}
						options={facets[d.data as string] ?? []}
						selected={ui.meta[d.data as string] ?? []}
						searchable={d.searchable}
						onchange={(v) => update(setMeta(ui, d.data as string, v))}
						onopen={() => loadFacets(d.data as string)}
					/>
				{/each}
				{#if config.search}
					<div class="flex min-w-60 flex-1 items-center gap-2 rounded-md border border-neutral-300 px-2 dark:border-neutral-700">
						<svg class="h-4 w-4 text-neutral-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m21 21-5.197-5.197m0 0A7.5 7.5 0 1 0 5.196 5.196a7.5 7.5 0 0 0 10.607 10.607Z" /></svg>
						<label for="ov-search" class="sr-only">{config.search.title}</label>
						<input
							id="ov-search"
							type="search"
							class="w-full bg-transparent py-1.5 text-sm outline-none"
							placeholder={config.search.title}
							value={searchInput}
							oninput={(e) => onSearchInput((e.currentTarget as HTMLInputElement).value)}
							autocomplete="off"
						/>
					</div>
				{/if}
			</div>
		{/if}

		{#if locked}
			<p class="text-sm text-neutral-600 dark:text-neutral-400">Du ser visningens standardfiltrering. Filtrering og søgning kræver søgerettighed.</p>
		{/if}

		{#if chipList.length}
			<div class="flex flex-wrap items-center gap-2 text-sm">
				<span class="text-neutral-600 dark:text-neutral-400">Aktive filtre:</span>
				{#each chipList as chip (chip.key)}
					<span class="flex items-center gap-1 rounded-full bg-gray-200 px-2 py-0.5 dark:bg-gray-800">
						<span>{chip.label}</span>
						<button
							type="button"
							class="cursor-pointer"
							aria-label="Fjern filter {chip.label}"
							onclick={() => {
								if (chip.key === 'q') searchInput = '';
								update(removeChip(ui, chip.key));
							}}>✕</button
						>
					</span>
				{/each}
				<button type="button" class="cursor-pointer text-violet-700 underline dark:text-violet-300" onclick={onClearAll}>Ryd alle</button>
			</div>
		{/if}
	</div>

	{#if error}
		<div class="p-3"><ErrorBanner errorMessage={error} /></div>
	{/if}

	{#if data}
		<div class:opacity-60={loading} class="transition-opacity">
			<OverviewTable {data} {config} {ui} onstate={update} {controller} onReload={reload} {onClearAll} onOpenRun={(id) => showRun(id)} {filtered} />
			<Pagination total={data.total} size={data.size} page={ui.page} onpage={(p) => update({ ...ui, page: p })} />
		</div>
	{:else if loading}
		<p class="p-6 text-center" aria-live="polite">Henter data …</p>
	{/if}
</section>

<ViewModal {controller} />
{#if openRun !== null}
	<RunModal runId={openRun} onclose={() => showRun(null)} onchanged={() => reload()} />
{/if}
