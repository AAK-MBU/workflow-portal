<script lang="ts">
	/**
	 * Case page, the entry from SBSYS: runs per workflow type with the same
	 * step circles, step popup and views as the overview (K2–K4), and start
	 * buttons per workflow type.
	 */
	import { invalidateAll } from '$app/navigation';
	import { bffJson, errorMessage, postJson } from '$lib/api';
	import { ActionController } from '$lib/actions/controller.svelte';
	import { closePopovers } from '$lib/actions/popovers';
	import ViewModal from '$lib/actions/ViewModal.svelte';
	import StartModal from '$lib/cases/StartModal.svelte';
	import type { StartForm } from '$lib/cases';
	import ErrorBanner from '$lib/ErrorBanner.svelte';
	import RunProgress from '$lib/RunProgress.svelte';
	import StepCellView from '$lib/overview/StepCellView.svelte';
	import Spinner from '$lib/ui/Spinner.svelte';
	import { showToast } from '$lib/toast.svelte';
	import { RUN_LABELS, fmtDateTime } from '$lib/overview/status';

	let { data } = $props();

	let starting = $state<string | null>(null);
	let error = $state<string | null>(null);
	let startForm = $state<{ workflow: string; label: string; form: StartForm } | null>(null);

	async function reload() {
		try {
			await invalidateAll();
		} catch (e) {
			error = errorMessage(e);
		}
	}

	const controller = new ActionController(() => data.urls.actions, () => void reload(), closePopovers);

	async function started(label: string | null) {
		startForm = null;
		showToast(`${label ?? 'Workflowet'} er startet`);
		await reload();
	}

	async function start(workflow: string, label: string | null) {
		if (!data.urls.start || starting) return;
		starting = workflow;
		error = null;
		try {
			const form = await bffJson<StartForm>(`${data.urls.start}/${encodeURIComponent(workflow)}/start-form`);
			if (form.schema) {
				startForm = { workflow, label: label ?? 'workflow', form };
				return;
			}
			await postJson(data.urls.start, { workflow });
			await started(label);
		} catch (e) {
			error = errorMessage(e, 'Workflowet kunne ikke startes. Prøv igen.');
		} finally {
			starting = null;
		}
	}
</script>

<svelte:head><title>Sag {data.case.case_number ?? data.case.case_id}</title></svelte:head>

<div class="mb-6">
	<p class="text-sm uppercase tracking-wide text-neutral-500">{data.case.case_system}</p>
	<h1 class="text-2xl font-bold">Sag {data.case.case_number ?? data.case.case_id}</h1>
	<p class="text-neutral-700 dark:text-neutral-300">Enhed: {data.case.enhed ?? '–'}</p>
</div>

{#if error}<ErrorBanner errorMessage={error} />{/if}

<div class="grid gap-6">
	{#each data.groups as group (group.process_id)}
		<section class="rounded-md border border-neutral-300 dark:border-neutral-800">
			<div class="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-300 bg-gray-200 p-3 dark:border-neutral-800 dark:bg-gray-800">
				<h2 class="font-medium">
					{group.label ?? `Workflow ${group.process_id}`}
					<span class="text-sm font-normal text-neutral-600 dark:text-neutral-400">({group.runs.length})</span>
					{#if group.overview_url}
						<a class="ml-2 text-sm font-normal text-violet-700 underline dark:text-violet-300" href={group.overview_url}>Se i oversigten</a>
					{/if}
				</h2>
				{#if data.can_start && group.workflow}
					<button
						type="button"
						class="inline-flex cursor-pointer items-center gap-2 rounded-[7px] border border-transparent bg-[#7C3AED] px-3 py-2 text-[0.86rem] font-semibold text-white hover:bg-[#6D28D9] disabled:cursor-default disabled:opacity-60"
						disabled={starting !== null}
						onclick={() => start(group.workflow as string, group.label)}
					>
						{#if starting === group.workflow}<Spinner />{/if}
						Start {group.label}
					</button>
				{/if}
			</div>
			{#if group.runs.length}
				<div class="overflow-x-auto">
					<table class="ov-table w-full border-collapse">
						<thead class="bg-gray-100 dark:bg-gray-900">
							<tr>
								<th scope="col" class="meta sticky-col px-3 py-2 align-bottom"><span class="th-label text-xs font-medium">Forløb</span></th>
								{#each group.steps as s (s.step_id)}
									<th scope="col" class="step px-1 py-2 align-bottom"><span class="th-label mx-auto text-xs font-medium" title={s.name}>{s.name}</span></th>
								{/each}
							</tr>
						</thead>
						<tbody>
							{#each group.runs as run (run.id)}
								<tr class="hover:bg-neutral-100 dark:hover:bg-gray-800">
									<td class="meta sticky-col px-3 py-3 text-sm">
										<div class="font-medium">{RUN_LABELS[run.status] ?? run.status}</div>
										<div class="text-xs text-neutral-600 dark:text-neutral-400">Oprettet {fmtDateTime(run.created_at)}</div>
										<div class="mt-1"><RunProgress current={run.current_step} status={run.status} /></div>
									</td>
									{#each group.steps as s, i (s.step_id)}
										<StepCellView step={run.steps?.[i] ?? null} columnName={s.name} {controller} onRerun={() => void reload()} />
									{/each}
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{:else}
				<p class="p-3 text-sm text-neutral-600 dark:text-neutral-400">Ingen forløb endnu.</p>
			{/if}
		</section>
	{:else}
		<p>Sagen har ingen forløb, og der er ingen workflowtyper at starte.</p>
	{/each}
	{#if data.truncated}<p class="text-sm">Kun de første 100 forløb vises.</p>{/if}
</div>

<ViewModal {controller} />
{#if startForm && data.urls.start}
	{@const current = startForm}
	<StartModal
		url={data.urls.start}
		workflow={current.workflow}
		label={current.label}
		form={current.form}
		onclose={() => (startForm = null)}
		onstarted={() => void started(current.label)}
	/>
{/if}
