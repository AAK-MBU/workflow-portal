<script lang="ts">
	/**
	 * The overview table (K1.1–K1.7, K1.14): a button that opens the run, the
	 * metadata columns, Sidste tidsfrist and Status, then one column per step
	 * (one workflow type) or Workflow + Forløb (several). Sorting in the headers.
	 */
	import type { ActionController } from '$lib/actions/controller.svelte';
	import type { DataPage, OverviewConfig } from '$lib/types';
	import MetaCellView from './MetaCellView.svelte';
	import ProgressCell from './ProgressCell.svelte';
	import StepCellView from './StepCellView.svelte';
	import { SORT_FIELD_LABELS, STEP_BG, fmtDate, runChip, runWaitText } from './status';
	import { clearSort, cycleMetaSort, parseStepSort, pickStepSort, type UiState } from './state';

	let {
		data,
		config,
		ui,
		onstate,
		controller,
		onReload,
		onClearAll,
		onOpenRun,
		filtered
	}: {
		data: DataPage;
		config: OverviewConfig;
		ui: UiState;
		onstate: (s: UiState) => void;
		controller: ActionController;
		onReload: () => void;
		onClearAll: () => void;
		onOpenRun: (runId: number) => void;
		filtered: boolean;
	} = $props();

	let openMenu = $state<number | null>(null);

	const stepSort = $derived(parseStepSort(ui.orderBy));
	const effectiveOrder = $derived(ui.orderBy ?? data.order_by);
	const effectiveDir = $derived(ui.orderBy ? (ui.dir ?? 'asc') : data.sort_direction);
	const stepFields = $derived(config.sort.step_fields);
	const single = $derived(data.mode === 'steps');
	const colCount = $derived(3 + data.columns.meta.length + (single ? data.columns.steps.length : 2));
	const timeField = $derived(
		stepSort && (stepSort.field === 'started_at' || stepSort.field === 'finished_at')
			? (stepSort.field as 'started_at' | 'finished_at')
			: null
	);

	function ariaSort(field: string): 'ascending' | 'descending' | 'none' {
		if (effectiveOrder !== field) return 'none';
		return effectiveDir === 'desc' ? 'descending' : 'ascending';
	}

	function mark(field: string): string {
		if (ui.orderBy !== field) return '';
		return (ui.dir ?? 'asc') === 'asc' ? ' ↑' : ' ↓';
	}

	function onWindowClick(e: MouseEvent) {
		if (openMenu !== null && !(e.target as Element)?.closest?.('[data-step-menu]')) openMenu = null;
	}
</script>

<svelte:window onclick={onWindowClick} onkeydown={(e) => e.key === 'Escape' && (openMenu = null)} />

<div class="overflow-x-auto">
	<table class="ov-table w-full border-collapse">
		<thead class="bg-gray-200 dark:bg-gray-800">
			<tr>
				<th scope="col" class="sticky-col px-2 py-2 align-bottom"><span class="th-label text-xs font-medium dark:text-gray-300">Åbn workflow</span></th>
				{#each data.columns.meta as col (col.key)}
					<th scope="col" class="meta px-3 py-2 align-bottom" aria-sort={col.is_sortable ? ariaSort(col.data) : undefined}>
						{#if col.is_sortable}
							<button
								type="button"
								class="col-btn flex cursor-pointer items-end gap-1 rounded px-1 text-left text-xs font-medium dark:text-gray-300"
								title="Sortér efter {col.label}"
								onclick={() => onstate(cycleMetaSort(ui, col.data))}
							>
								<span class="th-label">{col.label}<span aria-hidden="true">{mark(col.data)}</span></span>
								{#if ui.orderBy !== col.data}
									<svg class="h-3 w-3 shrink-0 opacity-60" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M3 7.5 7.5 3m0 0L12 7.5M7.5 3v13.5m13.5 0L16.5 21m0 0L12 16.5m4.5 4.5V7.5" /></svg>
								{/if}
							</button>
						{:else}
							<span class="th-label px-1 text-xs font-medium dark:text-gray-300" title={col.label}>{col.label}</span>
						{/if}
					</th>
				{/each}
				<th scope="col" class="meta px-3 py-2 align-bottom" aria-sort={ariaSort('deadline')}>
					<button type="button" class="inline-flex cursor-pointer items-center gap-1 px-1 text-xs font-medium dark:text-gray-300" title="Sortér efter sidste tidsfrist" onclick={() => onstate(cycleMetaSort(ui, 'deadline'))}>
						<span class="th-label">Sidste tidsfrist<span aria-hidden="true">{mark('deadline')}</span></span>
					</button>
				</th>
				<th scope="col" class="meta px-3 py-2 align-bottom"><span class="th-label px-1 text-xs font-medium dark:text-gray-300">Status</span></th>
				{#if single}
					{#each data.columns.steps as s (s.step_id)}
						{@const sorted = stepSort?.stepId === String(s.step_id)}
						<th scope="col" class="step relative px-1 py-2 align-bottom" aria-sort={sorted ? ((ui.dir ?? 'asc') === 'asc' ? 'ascending' : 'descending') : undefined}>
							{#if stepFields.length}
								<div data-step-menu>
									<button
										type="button"
										class="col-btn mx-auto flex cursor-pointer items-end gap-1 rounded px-1 text-xs dark:text-gray-300 {sorted ? 'font-bold text-violet-700 dark:text-violet-300' : 'font-medium'}"
										aria-haspopup="menu"
										aria-expanded={openMenu === s.step_id}
										title={s.name}
										onclick={() => (openMenu = openMenu === s.step_id ? null : s.step_id)}
									>
										<span class="th-label">{s.name}{#if sorted}<span aria-hidden="true">{(ui.dir ?? 'asc') === 'asc' ? ' ↑' : ' ↓'}</span>{/if}</span>
										<svg class="h-3 w-3 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" /></svg>
									</button>
									{#if openMenu === s.step_id}
										<div role="menu" aria-label="Sortér {s.name}" class="absolute left-1/2 top-full z-20 mt-1 w-48 -translate-x-1/2 rounded-md border border-neutral-300 bg-white p-1 text-left text-sm shadow-lg dark:border-neutral-700 dark:bg-gray-900">
											<p class="px-2 py-1 text-xs text-neutral-500">Sortér efter</p>
											{#each stepFields as f (f)}
												{@const checked = sorted && stepSort?.field === f}
												<button
													type="button"
													role="menuitemradio"
													aria-checked={checked}
													class="dd-item flex w-full cursor-pointer justify-between rounded px-2 py-1 hover:bg-gray-100 dark:hover:bg-gray-800 {checked ? 'font-semibold' : ''}"
													onclick={() => {
														onstate(pickStepSort(ui, s.step_id, f));
													}}
												>
													<span>{SORT_FIELD_LABELS[f] ?? f}</span>
													<span aria-hidden="true">{checked ? ((ui.dir ?? 'asc') === 'asc' ? '↑' : '↓') : ''}</span>
												</button>
											{/each}
											{#if sorted}
												<div class="my-1 border-t border-neutral-200 dark:border-neutral-700"></div>
												<button type="button" role="menuitem" class="w-full cursor-pointer rounded px-2 py-1 text-left hover:bg-gray-100 dark:hover:bg-gray-800" onclick={() => { openMenu = null; onstate(clearSort(ui)); }}>Fjern sortering</button>
											{/if}
										</div>
									{/if}
								</div>
							{:else}
								<span class="th-label mx-auto px-1 text-xs font-medium dark:text-gray-300" title={s.name}>{s.name}</span>
							{/if}
						</th>
					{/each}
				{:else}
					<th scope="col" class="meta px-3 py-2 align-bottom" aria-sort={ariaSort('process_name')}>
						<button type="button" class="col-btn flex cursor-pointer items-end gap-1 rounded px-1 text-xs font-medium dark:text-gray-300" onclick={() => onstate(cycleMetaSort(ui, 'process_name'))}>
							<span class="th-label">Workflow<span aria-hidden="true">{mark('process_name')}</span></span>
						</button>
					</th>
					<th scope="col" class="px-3 py-2 text-left align-bottom">
						<span class="th-label text-xs font-medium dark:text-gray-300">Forløb</span>
						<span class="block text-[11px] font-normal text-neutral-500">Vælg én workflowtype for at se og sortere på de enkelte steps</span>
					</th>
				{/if}
			</tr>
		</thead>
		<tbody>
			{#each data.rows as row (row.id)}
				{@const chip = runChip(row)}
				<tr class="hover:bg-neutral-100 dark:hover:bg-gray-800">
					<td class="sticky-col px-2 py-2 text-center">
						<button
							type="button"
							class="inline-flex h-9 w-9 cursor-pointer items-center justify-center rounded-md border border-violet-400/60 text-violet-700 hover:bg-violet-100 dark:text-violet-300 dark:hover:bg-violet-950"
							aria-label="Åbn workflowet {row.process_name ?? ''} på {row.entity_id ?? ''}"
							title="Åbn workflow"
							onclick={() => onOpenRun(row.id)}
						>
							<svg class="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M3.75 3.75h4.5v4.5h-4.5zM15.75 3.75h4.5v4.5h-4.5zM9.75 15.75h4.5v4.5h-4.5zM6 8.25v3.75h12V8.25M12 12v3.75" /></svg>
						</button>
					</td>
					{#each row.meta_cells as cell, i (i)}
						<MetaCellView {cell} label={data.columns.meta[i]?.label ?? ''} href={i === 0 ? row.case_url : undefined} />
					{/each}
					<td class="px-3 py-2 text-sm whitespace-nowrap {row.overdue ? 'font-semibold text-orange-700 dark:text-orange-300' : ''}">{fmtDate(row.deadline)}</td>
					<td class="px-3 py-2 text-sm">
						<span class="inline-flex items-center gap-1.5 whitespace-nowrap"><span class="{STEP_BG[chip.kind] ?? STEP_BG.pending} h-2 w-2 rounded-full" aria-hidden="true"></span>{chip.label}</span>
						<div class="text-xs text-neutral-600 dark:text-neutral-400">{runWaitText(row)}</div>
					</td>
					{#if single}
						{#each data.columns.steps as s, i (s.step_id)}
							<StepCellView
								step={row.steps?.[i] ?? null}
								columnName={s.name}
								timeField={stepSort?.stepId === String(s.step_id) ? timeField : null}
								{controller}
								onRerun={onReload}
							/>
						{/each}
					{:else}
						<td class="meta whitespace-nowrap px-3 py-3 text-sm dark:text-gray-300">{row.process_name ?? '–'}</td>
						<ProgressCell {row} />
					{/if}
				</tr>
			{:else}
				<tr>
					<td colspan={colCount} class="px-3 py-10 text-center dark:text-gray-300">
						<p class="mb-3">{filtered ? 'Ingen sager matcher filtrene' : 'Der er ingen sager at vise'}</p>
						{#if filtered}
							<button type="button" class="cursor-pointer rounded-md border border-neutral-400 px-3 py-1 text-sm hover:bg-gray-100 dark:hover:bg-gray-800" onclick={onClearAll}>Ryd alle filtre</button>
						{/if}
					</td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>
