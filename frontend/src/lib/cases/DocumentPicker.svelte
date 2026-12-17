<script lang="ts" module>
	import { getContext, setContext } from 'svelte';

	const KEY = Symbol('case-documents');
	/** The BFF URL of the case's documents, set by the start form. */
	export const setDocumentsUrl = (url: string) => setContext(KEY, url);
</script>

<script lang="ts">
	/**
	 * `ui:widget: "sbsys-documents"`: the value is a list of document ids from the case. The documents are
	 * listed by the BFF (today sample data; later SBSYS). Only the ids are sent.
	 */
	import { bffJson, errorMessage } from '$lib/api';
	import type { WidgetProps } from '$lib/forms';
	import CloseIcon from '$lib/Icons/Close.svelte';
	import { fmtDate } from '$lib/overview/status';

	type Doc = { id: string; title: string; date: string | null };

	let { id, value, disabled, readonly, describedBy, onchange }: WidgetProps = $props();

	const url = getContext<string>(KEY);
	let docs = $state<Doc[] | null>(null);
	let loadError = $state<string | null>(null);
	let open = $state(false);
	let draft = $state<string[]>([]);
	let q = $state('');

	// RJSF may fill the list with empty entries; only document ids count.
	const chosen = $derived(Array.isArray(value) ? (value as unknown[]).filter((v): v is string => typeof v === 'string' && v !== '') : []);
	const chosenDocs = $derived(chosen.map((d) => docs?.find((x) => x.id === d) ?? { id: d, title: d, date: null }));
	const shown = $derived(
		(docs ?? []).filter((d) => !q.trim() || `${d.title} ${d.id}`.toLowerCase().includes(q.trim().toLowerCase()))
	);

	async function load() {
		if (docs || !url) return;
		try {
			docs = (await bffJson<{ documents: Doc[] }>(url)).documents;
			loadError = null;
		} catch (e) {
			loadError = errorMessage(e, 'Dokumenterne på sagen kunne ikke hentes.');
		}
	}
	$effect(() => {
		void load();
	});

	function openPicker() {
		draft = [...chosen];
		q = '';
		open = true;
		void load();
	}
	function toggle(docId: string, on: boolean) {
		draft = on ? [...draft, docId] : draft.filter((d) => d !== docId);
	}
	function confirm() {
		const order = (docs ?? []).map((d) => d.id);
		const next = [...draft].sort((a, b) => order.indexOf(a) - order.indexOf(b));
		onchange(next.length ? next : undefined);
		open = false;
	}
	function remove(docId: string) {
		const next = chosen.filter((d) => d !== docId);
		onchange(next.length ? next : undefined);
	}
</script>

<svelte:window onkeydowncapture={(e) => { if (open && e.key === 'Escape') { e.stopPropagation(); open = false; } }} />

<button
	{id}
	type="button"
	class="pov-input flex w-full cursor-pointer items-center justify-between text-left"
	aria-haspopup="dialog"
	aria-describedby={describedBy}
	disabled={disabled || readonly}
	onclick={openPicker}
>
	<span class={chosen.length ? '' : 'text-neutral-500'}>
		{chosen.length === 0 ? 'Vælg dokumenter fra sagen …' : chosen.length === 1 ? '1 dokument valgt · klik for at ændre' : `${chosen.length} dokumenter valgt · klik for at ændre`}
	</span>
</button>
{#if chosenDocs.length}
	<ul class="mt-2 grid gap-1">
		{#each chosenDocs as d (d.id)}
			<li class="flex items-center justify-between gap-2 rounded-md border border-neutral-300 px-2 py-1 text-sm dark:border-neutral-700">
				<span><span class="font-medium">{d.title}</span> <span class="text-xs text-neutral-600 dark:text-neutral-400">{d.id}{d.date ? ` · ${fmtDate(d.date)}` : ''}</span></span>
				{#if !disabled && !readonly}
					<button type="button" class="cursor-pointer rounded p-1 hover:bg-violet-200 dark:hover:bg-violet-800" aria-label="Fjern {d.title}" onclick={() => remove(d.id)}><CloseIcon /></button>
				{/if}
			</li>
		{/each}
	</ul>
{/if}

{#if open}
	<div class="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-neutral-900/50 p-4 pt-16">
		<div role="dialog" aria-modal="true" aria-labelledby="{id}-dlg" class="w-full max-w-2xl rounded-md border border-neutral-300 bg-white shadow-xl dark:border-neutral-800 dark:bg-gray-900 dark:text-white">
			<div class="flex items-center justify-between border-b border-neutral-300 p-3 dark:border-neutral-800">
				<h3 id="{id}-dlg" class="font-medium">Vælg dokumenter fra sagen</h3>
				<button type="button" class="cursor-pointer rounded p-1 hover:bg-violet-200 dark:hover:bg-violet-800" aria-label="Luk uden at vælge dokumenter" onclick={() => (open = false)}><CloseIcon /></button>
			</div>
			<div class="p-3">
				<label class="sr-only" for="{id}-q">Søg i dokumenter</label>
				<input id="{id}-q" type="search" class="pov-input w-full" placeholder="Søg på titel eller ID" bind:value={q} autocomplete="off" />
			</div>
			<div class="max-h-[50vh] overflow-y-auto px-3">
				{#if loadError}
					<p role="alert" class="py-4 text-sm">{loadError}</p>
				{:else if !docs}
					<p class="py-4 text-sm">Henter dokumenter …</p>
				{:else}
					<table class="w-full text-left text-sm">
						<thead class="text-xs"><tr><th class="w-8 py-1"><span class="sr-only">Vælg</span></th><th class="py-1">Dokumenttitel</th><th class="py-1">ID</th><th class="py-1">Dato</th></tr></thead>
						<tbody>
							{#each shown as d (d.id)}
								<tr class="border-t border-neutral-200 dark:border-neutral-800">
									<td class="py-1.5"><input id="{id}-d-{d.id}" type="checkbox" checked={draft.includes(d.id)} onchange={(e) => toggle(d.id, e.currentTarget.checked)} /></td>
									<td class="py-1.5"><label for="{id}-d-{d.id}">{d.title}</label></td>
									<td class="py-1.5 text-xs">{d.id}</td>
									<td class="py-1.5 whitespace-nowrap">{fmtDate(d.date)}</td>
								</tr>
							{:else}
								<tr><td colspan="4" class="py-4 text-center">Ingen dokumenter matcher søgningen.</td></tr>
							{/each}
						</tbody>
					</table>
				{/if}
			</div>
			<div class="flex items-center justify-between gap-2 border-t border-neutral-300 p-3 dark:border-neutral-800">
				<span class="text-sm">{draft.length} valgt</span>
				<div class="flex gap-2">
					<button type="button" class="cursor-pointer rounded-md border border-neutral-400 px-3 py-1.5 text-sm" onclick={() => (open = false)}>Annuller</button>
					<button type="button" class="cursor-pointer rounded-md bg-[#7C3AED] px-3 py-1.5 text-sm font-semibold text-white hover:bg-[#6D28D9]" onclick={confirm}>
						{draft.length === 1 ? 'Vælg 1 dokument' : `Vælg ${draft.length} dokumenter`}
					</button>
				</div>
			</div>
		</div>
	</div>
{/if}
