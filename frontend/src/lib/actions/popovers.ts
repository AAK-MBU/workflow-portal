/** Close every open native popover (step popups) before a view opens. */
export function closePopovers(): void {
	for (const el of document.querySelectorAll<HTMLElement>('[popover]')) {
		if (el.matches(':popover-open')) el.hidePopover();
	}
}
