/**
 * Step-popup and view buttons (K2–K4).
 *
 * - Loading follows the button's ``expects`` (K3.3/K3.4): ``view`` opens the
 *   view shell at once, ``close`` (or missing) shows a spinner in the button.
 * - The actual response always wins (K3.5): view replaces, close closes +
 *   toast + reload, redirect opens https:// in a new tab (K3.8).
 * - While a call is pending, all other buttons are disabled (K3.6).
 * - A technical error shows an ErrorBanner and keeps the entered values (K3.7).
 * - ✕ closes without a call; a late answer is then ignored (K4.4).
 */
import { BffError, postJson } from '$lib/api';
import { toSubmitData } from '$lib/forms';
import { showToast } from '$lib/toast.svelte';
import type { Action, ActionResponse, ViewPayload } from '$lib/types';

export type Modal =
	| { kind: 'loading'; title: string; error: boolean }
	| { kind: 'view'; view: ViewPayload; formData: Record<string, unknown>; error: boolean; loadingTitle?: string };

export const ACTION_ERROR = 'Handlingen kunne ikke udføres. Prøv igen, eller kontakt support, hvis fejlen fortsætter.';

export const CONFLICT_FALLBACK = 'Handlingen kan ikke længere udføres. Genindlæs siden for at se den aktuelle status.';

/** 409 from the API: the step no longer allows the action (e.g. task already sent). */
export function conflictMessage(e: unknown): string | null {
	if (!(e instanceof BffError) || e.status !== 409) return null;
	const detail = (e.body as { detail?: unknown } | null)?.detail;
	return typeof detail === 'string' && detail.trim() ? detail : CONFLICT_FALLBACK;
}

export function safeRedirectUrl(url: unknown): string | null {
	if (typeof url !== 'string') return null;
	try {
		const u = new URL(url);
		return u.protocol === 'https:' ? u.toString() : null;
	} catch {
		return null;
	}
}

export class ActionController {
	pendingRef = $state<string | null>(null);
	modal = $state<Modal | null>(null);
	/** ref of a popup button whose call failed technically (K3.7 in the popup). */
	popoverErrorRef = $state<string | null>(null);
	/** Text for the last technical error: the API's message on 409, else ACTION_ERROR. */
	errorText = $state<string>(ACTION_ERROR);
	private gen = 0;

	constructor(
		private url: () => string,
		private onReload: () => void,
		private closePopovers: () => void = () => {}
	) {}

	get busy(): boolean {
		return this.pendingRef !== null;
	}

	/** ✕ in the view: no call; a pending answer is ignored. */
	hardClose(): void {
		this.gen++;
		this.pendingRef = null;
		this.modal = null;
	}

	async press(action: Action, from: 'popover' | 'view'): Promise<void> {
		if (this.pendingRef !== null) return;
		const expects = action.expects === 'view' ? 'view' : 'close';
		const my = this.gen;
		const previous = this.modal;
		let formData: Record<string, unknown> = {};
		if (from === 'view' && previous?.kind === 'view') {
			formData = toSubmitData(previous.view.schema, previous.view.uiSchema, previous.formData);
		}
		this.pendingRef = action.ref;
		this.popoverErrorRef = null;
		if (expects === 'view') {
			if (from === 'popover') this.closePopovers();
			this.modal = { kind: 'loading', title: action.label, error: false };
		} else if (previous?.kind === 'view') {
			this.modal = { ...previous, error: false };
		}

		let res: ActionResponse;
		try {
			res = await postJson<ActionResponse>(this.url(), { ref: action.ref, formData });
		} catch (e) {
			if (my !== this.gen) return;
			this.pendingRef = null;
			this.errorText = conflictMessage(e) ?? ACTION_ERROR;
			if (previous?.kind === 'view') {
				this.modal = { ...previous, error: true }; // values kept (K3.7)
			} else if (expects === 'view') {
				this.modal = { kind: 'loading', title: action.label, error: true };
			} else {
				this.popoverErrorRef = action.ref;
			}
			if (!(e instanceof BffError)) console.error(e);
			return;
		}
		if (my !== this.gen) return;
		this.pendingRef = null;

		if (res.type === 'view' && res.view) {
			this.closePopovers();
			this.modal = { kind: 'view', view: res.view, formData: structuredClone(res.view.formData ?? {}), error: false };
			return;
		}
		if (res.type === 'redirect') {
			// Loading goes; an open view stays open, a waiting shell closes.
			this.modal = previous?.kind === 'view' ? { ...previous, error: false } : null;
			this.openRedirect(res.url);
			return;
		}
		// close (and anything else the API should not send)
		this.modal = null;
		if (res.type === 'close' && res.message) showToast(res.message);
		this.onReload();
	}

	openRedirect(url: unknown): void {
		const safe = safeRedirectUrl(url);
		if (!safe) {
			showToast('Adressen blev ikke åbnet, fordi den ikke er en sikker https-adresse.', { tone: 'error' });
			return;
		}
		let w: Window | null = null;
		try {
			w = window.open(safe, '_blank');
			if (w) w.opener = null;
		} catch {
			w = null;
		}
		if (!w) showToast('Siden blev ikke åbnet automatisk.', { link: safe });
	}
}
