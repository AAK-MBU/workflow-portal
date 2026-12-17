<script lang="ts">
	/** Mine sager: the user's cases (search, paging, Enhed and status) and "Tildelte forløb". */
	import { goto, replaceState } from '$app/navigation';
	import { page as appPage } from '$app/state';
	import { errorMessage, postJson } from '$lib/api';
	import ErrorBanner from '$lib/ErrorBanner.svelte';
	import Pagination from '$lib/overview/Pagination.svelte';
	import { RUN_LABELS, fmtDate, fmtDateTime, runChip, runWaitText } from '$lib/overview/status';
	import RunModal from './RunModal.svelte';
	import type { MyCases } from './types';

	let { initial, search }: { initial: MyCases; search: string } = $props();

	// svelte-ignore state_referenced_locally
	const params = new URLSearchParams(search);
	// svelte-ignore state_referenced_locally
	let result = $state<MyCases>(initial);
	let q = $state('');
	let qApplied = $state('');
	let enhed = $state(params.get('enhed') ?? '');
	let status = $state(params.get('run_status') ?? '');
	let page = $state(Math.max(1, parseInt(params.get('page') ?? '1', 10) || 1));
	let error = $state<string | null>(null);
	let loading = $state(false);
	let first = true;

	const MIN_SEARCH = 2;
	let timer: ReturnType<typeof setTimeout> | undefined;
	function onInput(value: string) {
		q = value;
		clearTimeout(timer);
		timer = setTimeout(() => {
			const v = value.trim();
			const next = v.length >= MIN_SEARCH ? v : '';
			if (next !== qApplied) {
				qApplied = next;
				page = 1;
			}
		}, 300);
	}

	const listQuery = () => ({ q: qApplied || null, enhed: enhed || null, run_status: status || null, page, size: 20 });

	let seq = 0;
	$effect(() => {
		const body = listQuery();
		const url = new URL(window.location.href);
		for (const [k, v] of [['enhed', enhed], ['run_status', status], ['page', page > 1 ? String(page) : '']]) {
			if (v) url.searchParams.set(k, v);
			else url.searchParams.delete(k);
		}
		if (url.href !== window.location.href) {
			try {
				replaceState(url, {});
			} catch {
				history.replaceState(history.state, '', url);
			}
		}
		if (first) {
			first = false;
			return; // the server load already fetched this state
		}
		fetchCases(body);
	});

	function fetchCases(body: Record<string, unknown>) {
		const my = ++seq;
		loading = true;
		postJson<MyCases>('/bff/me/cases', body)
			.then((r) => {
				if (my === seq) {
					result = r;
					error = null;
				}
			})
			.catch((e) => {
				if (my === seq) error = errorMessage(e);
			})
			.finally(() => {
				if (my === seq) loading = false;
			});
	}

	// The run view's address is /?run=<id>, so it can be linked to and Back closes it.
	const openRun = $derived(/^\d+$/.test(appPage.url.searchParams.get('run') ?? '') ? Number(appPage.url.searchParams.get('run')) : null);

	function runHref(id: number | null): string {
		const query = new URLSearchParams(appPage.url.searchParams);
		for (const [k, v] of [['enhed', enhed], ['run_status', status], ['page', page > 1 ? String(page) : '']]) {
			if (v) query.set(k, v);
			else query.delete(k);
		}
		if (id === null) query.delete('run');
		else query.set('run', String(id));
		const qs = query.toString();
		return qs ? `/?${qs}` : '/';
	}

	function closeRun() {
		void goto(runHref(null), { noScroll: true, keepFocus: true });
	}
</script>

<h1 class="mb-4 text-2xl font-bold">Mine sager</h1>

<section class="mb-8 rounded-md border border-neutral-300 dark:border-neutral-800">
	<div class="flex flex-wrap items-center gap-2 border-b border-neutral-300 p-3 dark:border-neutral-800">
		<label class="sr-only" for="mc-q">Søg i sager</label>
		<input id="mc-q" type="search" placeholder="Søg på sagsnummer eller enhed" value={q} oninput={(e) => onInput((e.currentTarget as HTMLInputElement).value)} class="min-w-60 flex-1 rounded-md border border-neutral-300 bg-white px-2 py-1.5 text-sm dark:border-neutral-700 dark:bg-gray-950" autocomplete="off" />
		<label class="flex items-center gap-2 text-sm">Enhed
			<select bind:value={enhed} onchange={() => (page = 1)} class="rounded-md border border-neutral-300 bg-white px-2 py-1 dark:border-neutral-700 dark:bg-gray-950">
				<option value="">Alle</option>
				{#each result.enheder as e (e)}<option value={e}>{e}</option>{/each}
			</select>
		</label>
		<label class="flex items-center gap-2 text-sm">Status
			<select bind:value={status} onchange={() => (page = 1)} class="rounded-md border border-neutral-300 bg-white px-2 py-1 dark:border-neutral-700 dark:bg-gray-950">
				<option value="">Alle</option>
				{#each Object.entries(RUN_LABELS) as [value, label] (value)}<option {value}>{label}</option>{/each}
			</select>
		</label>
	</div>
	{#if error}<div class="p-3"><ErrorBanner errorMessage={error} /></div>{/if}
	<div class="overflow-x-auto transition-opacity" class:opacity-60={loading}>
		<table class="w-full text-left text-sm">
			<thead class="bg-gray-200 text-xs dark:bg-gray-800">
				<tr>
					<th class="px-3 py-2 font-medium">Sag</th>
					<th class="px-3 py-2 font-medium">Navn</th>
					<th class="px-3 py-2 font-medium">Enhed</th>
					<th class="px-3 py-2 font-medium">Forløb</th>
					<th class="px-3 py-2 font-medium">Seneste status</th>
					<th class="px-3 py-2 font-medium">Seneste forløb</th>
				</tr>
			</thead>
			<tbody>
				{#each result.cases.items as c (c.case_system + '/' + c.case_id)}
					<tr class="border-t border-neutral-200 hover:bg-neutral-100 dark:border-neutral-800 dark:hover:bg-gray-800">
						<td class="px-3 py-2"><a class="font-medium text-violet-700 underline dark:text-violet-300" href={c.url}>{c.case_number ?? c.case_id}</a></td>
						<td class="px-3 py-2">{c.navn ?? '–'}</td>
						<td class="px-3 py-2">{c.enhed ?? '–'}</td>
						<td class="px-3 py-2 tabular-nums">{c.run_count ?? 0}</td>
						<td class="px-3 py-2">{c.latest_status ? (RUN_LABELS[c.latest_status] ?? c.latest_status) : '–'}</td>
						<td class="px-3 py-2">{fmtDateTime(c.latest_run_at)}</td>
					</tr>
				{:else}
					<tr><td colspan="6" class="px-3 py-8 text-center">Ingen sager matcher.</td></tr>
				{/each}
			</tbody>
		</table>
	</div>
	<Pagination total={result.cases.total} size={result.cases.size} page={result.cases.page} onpage={(p) => (page = p)} />
</section>

<section>
	<h2 class="mb-2 text-xl font-semibold">Tildelte forløb</h2>
	<p class="mb-3 text-sm text-neutral-600 dark:text-neutral-400">Forløb, du er tildelt, på sager du ellers ikke har adgang til.</p>
	{#if result.assigned.runs.length}
		<div class="overflow-x-auto rounded-md border border-neutral-300 dark:border-neutral-800">
			<table class="w-full text-left text-sm">
				<thead class="bg-gray-200 text-xs dark:bg-gray-800">
					<tr><th class="px-3 py-2 font-medium">Workflow</th><th class="px-3 py-2 font-medium">Navn</th><th class="px-3 py-2 font-medium">Enhed</th><th class="px-3 py-2 font-medium">Sidste tidsfrist</th><th class="px-3 py-2 font-medium">Status</th><th class="px-3 py-2 font-medium">Forløb</th></tr>
				</thead>
				<tbody>
					{#each result.assigned.runs as run (run.id)}
						<tr class="border-t border-neutral-200 dark:border-neutral-800">
							<td class="px-3 py-2">
								<a class="font-medium text-violet-700 underline dark:text-violet-300" href={runHref(run.id)} data-sveltekit-noscroll>{run.process_name ?? run.process_id}</a>
							</td>
							<td class="px-3 py-2">{(run.meta?.navn as string) ?? '–'}</td>
							<td class="px-3 py-2">{(run.meta?.enhed as string) ?? '–'}</td>
							<td class="px-3 py-2 whitespace-nowrap {run.overdue ? 'font-semibold text-orange-700 dark:text-orange-300' : ''}">{fmtDate(run.deadline)}</td>
							<td class="px-3 py-2">{runChip(run).label}</td>
							<td class="px-3 py-2">{runWaitText(run)}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		{#if result.assigned.truncated}<p class="mt-2 text-sm">Kun de første 50 vises.</p>{/if}
	{:else}
		<p class="text-sm">Du har ingen tildelte forløb.</p>
	{/if}
</section>

{#if openRun !== null}
	<RunModal runId={openRun} onclose={closeRun} onchanged={() => fetchCases(listQuery())} />
{/if}
