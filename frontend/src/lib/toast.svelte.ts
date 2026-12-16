/** Temporary messages (close.message, redirect fallback, K3.2/K3.8). */
export type Toast = { id: number; message: string; link?: string; tone?: 'info' | 'error' };

let next = 1;

export const toasts = $state<{ items: Toast[] }>({ items: [] });

export function showToast(message: string, opts: { link?: string; tone?: 'info' | 'error'; ms?: number } = {}): void {
	const id = next++;
	toasts.items.push({ id, message, link: opts.link, tone: opts.tone });
	setTimeout(() => dismissToast(id), opts.ms ?? (opts.link ? 8000 : 3500));
}

export function dismissToast(id: number): void {
	toasts.items = toasts.items.filter((t) => t.id !== id);
}
