<script lang="ts">
	/**
	 * Case page, the entry from SBSYS: all runs on the case in one table (Workflow, Startet, Sidste tidsfrist,
	 * Status, Forløb) with quick filters. A row opens the run view; "Start nyt flow" opens the start form.
	 */
	import { invalidateAll } from '$app/navigation';
	import { errorMessage } from '$lib/api';
	import ErrorBanner from '$lib/ErrorBanner.svelte';
	import RunModal from '$lib/cases/RunModal.svelte';
	import StartModal from '$lib/cases/StartModal.svelte';
	import type { CaseRun } from '$lib/cases';
	import { STEP_BG, TONE_DOT, cellKind, fmtDate, fmtDateTime, runChip, runWaitText, stepLabel } from '$lib/overview/status';
	import { showToast } from '$lib/toast.svelte';

	let { data } = $props();

	type Row = CaseRun & { label: string };
	type Quick = 'all' | 'ongoing' | 'overdue' | 'failed' | 'completed' | 'mine';
	const QUICK: { key: Quick; label: string; tone: string }[] = [
		{ key: 'all', label: 'Alle', tone: 'neutral' },
		{ key: 'ongoing', label: 'I gang', tone: 'ongoing' },
		{ key: 'overdue', label: 'Tidsfrist overskredet', tone: 'overdue' },
		{ key: 'failed', label: 'Fejlet', tone: 'failed' },
		{ key: 'completed', label: 'Gennemført', tone: 'success' },
		{ key: 'mine', label: 'Mine opgaver', tone: 'mine' }
	];

	let quick = $state<Quick>('all');
	let openRun = $state<number | null>(null);
	let startOpen = $state(false);
	let error = $state<string | null>(null);

	const rows = $derived<Row[]>(
		data.groups
			.flatMap((g) => g.runs.map((r) => ({ ...r, label: g.label ?? r.process_name ?? `Workflow ${g.process_id}` })))
			.sort((a, b) => String(b.created_at ?? '').localeCompare(String(a.created_at ?? '')))
	);
	const assigned = $derived(rows.some((r) => r.access?.sources?.includes('participant')));

	function matches(r: Row, key: Quick): boolean {
		const kind = runChip(r).kind;
		if (key === 'all') return true;
		if (key === 'ongoing') return kind === 'action_required';
		if (key === 'overdue') return kind === 'overdue';
		if (key === 'failed') return r.status === 'failed';
		if (key === 'completed') return r.status === 'completed';
		// a waiting step with a button for this user
		return (r.steps ?? []).some((s) => s && s.status === 'action_required' && (s.action_element?.actions?.length ?? 0) > 0);
	}
	const shown = $derived(rows.filter((r) => matches(r, quick)));

	async function reload() {
		try {
			await invalidateAll();
		} catch (e) {
			error = errorMessage(e);
		}
	}

	async function started(label: string) {
		startOpen = false;
		showToast(`${label} er startet`);
		await reload();
	}
</script>

<svelte:head><title>Sag {data.case.case_number ?? data.case.case_id}</title></svelte:head>

<nav aria-label="Brødkrumme" class="mb-3 text-sm">
	<a class="text-violet-700 underline dark:text-violet-300" href="/">Mine sager</a>
	<span aria-hidden="true" class="mx-1">/</span>
	<span aria-current="page">Sag {data.case.case_number ?? data.case.case_id}</span>
</nav>

<div class="mb-6 flex flex-wrap items-end justify-between gap-4">
	<div>
		<p class="text-sm uppercase tracking-wide text-neutral-500">{data.case.case_system}-sag</p>
		<h1 class="text-2xl font-bold">{data.case.case_number ?? data.case.case_id}</h1>
		<p class="text-neutral-700 dark:text-neutral-300">
			{[data.case.navn, data.case.enhed ?? '–', 'Adgang via sagen', assigned ? 'tildelt et forløb' : null].filter(Boolean).join(' · ')}
		</p>
	</div>
	{#if data.can_start && data.workflows.length}
		<button
			type="button"
			class="inline-flex cursor-pointer items-center gap-2 rounded-[7px] bg-[#7C3AED] px-4 py-2.5 font-semibold text-white hover:bg-[#6D28D9]"
			aria-haspopup="dialog"
			onclick={() => (startOpen = true)}
		>
			<svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.25" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" /></svg>
			Start nyt flow
		</button>
	{/if}
</div>

{#if error}<ErrorBanner errorMessage={error} />{/if}

<section aria-label="Flows på sagen" class="rounded-md border border-neutral-300 dark:border-neutral-800">
	<div class="flex flex-wrap gap-2 border-b border-neutral-300 p-3 dark:border-neutral-800" role="group" aria-label="Hurtigfiltre">
		{#each QUICK as q (q.key)}
			{@const count = rows.filter((r) => matches(r, q.key)).length}
			<button
				type="button"
				aria-pressed={quick === q.key}
				class="inline-flex cursor-pointer items-center gap-2 rounded-full border px-3 py-1 text-sm {quick === q.key ? 'border-violet-500 bg-violet-100 dark:bg-violet-950' : 'border-neutral-300 dark:border-neutral-700'}"
				onclick={() => (quick = q.key)}
			>
				<span class="h-2 w-2 rounded-full {TONE_DOT[q.tone] ?? TONE_DOT.neutral}" aria-hidden="true"></span>
				{q.label}
				<span class="rounded-full bg-neutral-200 px-1.5 text-xs dark:bg-neutral-800">{count}</span>
			</button>
		{/each}
	</div>
	<div class="overflow-x-auto">
		<table class="w-full text-left text-sm">
			<thead class="bg-gray-100 text-xs dark:bg-gray-900">
				<tr>
					<th scope="col" class="px-3 py-2 font-medium">Workflow</th>
					<th scope="col" class="px-3 py-2 font-medium">Startet</th>
					<th scope="col" class="px-3 py-2 font-medium">Sidste tidsfrist</th>
					<th scope="col" class="px-3 py-2 font-medium">Status</th>
					<th scope="col" class="px-3 py-2 font-medium">Forløb</th>
				</tr>
			</thead>
			<tbody>
				{#each shown as r (r.id)}
					{@const chip = runChip(r)}
					<tr class="cursor-pointer border-t border-neutral-200 hover:bg-neutral-100 dark:border-neutral-800 dark:hover:bg-gray-800" onclick={() => (openRun = r.id)}>
						<td class="px-3 py-3">
							<button type="button" class="cursor-pointer font-medium text-violet-700 underline dark:text-violet-300" aria-label="Åbn {r.label} fra {fmtDateTime(r.created_at)}" onclick={(e) => { e.stopPropagation(); openRun = r.id; }}>{r.label}</button>
						</td>
						<td class="px-3 py-3 whitespace-nowrap">{fmtDateTime(r.created_at)}</td>
						<td class="px-3 py-3 whitespace-nowrap {r.overdue ? 'font-semibold text-orange-700 dark:text-orange-300' : ''}">{fmtDate(r.deadline)}</td>
						<td class="px-3 py-3">
							<span class="inline-flex items-center gap-1.5 whitespace-nowrap"><span class="{STEP_BG[chip.kind] ?? STEP_BG.pending} h-2 w-2 rounded-full" aria-hidden="true"></span>{chip.label}</span>
						</td>
						<td class="px-3 py-3">
							<div class="flex items-center gap-3">
								<span class="flex gap-1" role="img" aria-label={(r.steps ?? []).filter((s) => s).map((s) => `${s!.name}: ${stepLabel(s!)}`).join(', ')}>
									{#each (r.steps ?? []).filter((s) => s) as s (s!.id)}
										<span class="{STEP_BG[cellKind(s!)] ?? STEP_BG.pending} h-3 w-3 rounded-full" aria-hidden="true"></span>
									{/each}
								</span>
								<span>{runWaitText(r)}</span>
								<span class="ml-auto text-violet-700 dark:text-violet-300" aria-hidden="true">Se forløb ›</span>
							</div>
						</td>
					</tr>
				{:else}
					<tr><td colspan="5" class="px-3 py-8 text-center">{rows.length ? 'Ingen flows matcher hurtigfilteret.' : 'Der er ingen flows på sagen endnu. Start et med Start nyt flow.'}</td></tr>
				{/each}
			</tbody>
		</table>
	</div>
	{#if data.truncated}<p class="p-3 text-sm">Kun de første 100 forløb vises.</p>{/if}
</section>

{#if openRun !== null}
	<RunModal runId={openRun} onclose={() => (openRun = null)} onchanged={() => void reload()} />
{/if}
{#if startOpen && data.urls.start}
	<StartModal
		url={data.urls.start}
		documentsUrl={`${data.urls.self}/documents`}
		workflows={data.workflows}
		onclose={() => (startOpen = false)}
		onstarted={(label) => void started(label)}
	/>
{/if}
