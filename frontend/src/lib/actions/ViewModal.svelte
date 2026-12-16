<script lang="ts">
	/**
	 * The view (K4) and its loading shell (K3.3, B.5). Driven by an ActionController.
	 */
	import { JsonForm, type ErrorSchema } from '$lib/forms';
	import CloseIcon from '$lib/Icons/Close.svelte';
	import Bell from '$lib/Icons/Bell.svelte';
	import ActionButton from './ActionButton.svelte';
	import { type ActionController } from './controller.svelte';

	let { controller }: { controller: ActionController } = $props();

	const modal = $derived(controller.modal);
	let dialogEl: HTMLDivElement | undefined = $state();

	function onKeydown(e: KeyboardEvent) {
		if (e.key === 'Escape' && controller.modal && !controller.busy) controller.hardClose();
	}

	$effect(() => {
		if (modal) dialogEl?.focus();
	});
</script>

<svelte:window onkeydown={onKeydown} />

{#if modal}
	<div class="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-neutral-900/40 p-4 pt-10">
		<div
			bind:this={dialogEl}
			tabindex="-1"
			class="w-full max-w-lg rounded-md border border-neutral-300 bg-white shadow-xl outline-none dark:border-neutral-800 dark:bg-gray-900 dark:text-white"
			role="dialog"
			aria-modal="true"
			aria-labelledby="view-title"
			aria-busy={modal.kind === 'loading' && !modal.error ? 'true' : undefined}
		>
			<div class="flex items-center justify-between gap-3 rounded-t-md border-b border-neutral-300 bg-gray-200 p-3 font-medium dark:border-neutral-800 dark:bg-gray-800 dark:text-white">
				<div>
					{#if modal.kind === 'view' && modal.view.subtitle}
						<p class="text-xs font-thin">{modal.view.subtitle}</p>
					{/if}
					<h2 id="view-title">{modal.kind === 'view' ? modal.view.title : modal.title}</h2>
				</div>
				<!-- ✕ closes without calling the API (K4.4) -->
				<button
					type="button"
					class="flex h-8 w-8 cursor-pointer items-center justify-center rounded-md text-gray-800 hover:bg-violet-300 dark:text-gray-300 dark:hover:bg-violet-600"
					aria-label="Luk"
					onclick={() => controller.hardClose()}
				>
					<CloseIcon />
				</button>
			</div>

			{#if modal.kind === 'loading'}
				<div class="grid gap-4 p-4" aria-hidden={modal.error ? undefined : 'true'}>
					{#if modal.error}
						{@render errorBanner()}
					{:else}
						{#each ['w-24', 'w-40', 'w-32'] as w (w)}
							<div class="grid gap-1.5">
								<div class="h-3 {w} animate-pulse rounded bg-gray-200 motion-reduce:animate-none dark:bg-gray-800"></div>
								<div class="h-8 animate-pulse rounded-md bg-gray-100 motion-reduce:animate-none dark:bg-gray-800/60"></div>
							</div>
						{/each}
					{/if}
				</div>
				<div class="flex justify-end gap-2 border-t border-neutral-400 px-4 py-3 dark:border-neutral-700" aria-hidden="true">
					<div class="h-[2.15rem] w-32 rounded-[7px] bg-gray-200 dark:bg-gray-800"></div>
				</div>
			{:else}
				<div class="grid max-h-[60vh] gap-4 overflow-y-auto p-4">
					{#if modal.error}{@render errorBanner()}{/if}
					<JsonForm
						schema={modal.view.schema}
						uiSchema={modal.view.uiSchema ?? {}}
						bind:formData={modal.formData}
						extraErrors={(modal.view.extraErrors ?? undefined) as ErrorSchema | undefined}
						disabled={controller.busy}
					/>
				</div>
				{#if modal.view.actions?.length}
					<div class="flex flex-wrap items-center justify-end gap-2 border-t border-neutral-400 px-4 py-3 dark:border-neutral-700">
						{#each modal.view.actions as action (action.ref)}
							<ActionButton
								{action}
								loading={controller.pendingRef === action.ref}
								disabled={controller.busy}
								onpress={(a) => controller.press(a, 'view')}
							/>
						{/each}
					</div>
				{/if}
			{/if}
		</div>
	</div>
{/if}

{#snippet errorBanner()}
	<div
		class="flex items-center rounded-md border border-rose-700 bg-rose-100 p-4 text-gray-950 dark:bg-gray-800 dark:text-white"
		role="alert"
	>
		<Bell className="h-5 w-5 mr-2 shrink-0" />
		<div><span class="font-medium">{controller.errorText}</span></div>
	</div>
{/snippet}
