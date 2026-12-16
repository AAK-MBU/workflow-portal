/**
 * Step icons arrive as SVG text from the API (K2.7). Only a cleaned <svg>
 * is rendered: no scripts, no event handlers, no external references.
 */
const DROP_TAGS = new Set(['script', 'foreignobject', 'iframe', 'image', 'use', 'a', 'style']);

export function sanitizeSvg(raw: string | null | undefined): string | null {
	if (!raw || typeof raw !== 'string' || typeof DOMParser === 'undefined') return null;
	const doc = new DOMParser().parseFromString(raw, 'image/svg+xml');
	const svg = doc.documentElement;
	if (!svg || svg.nodeName.toLowerCase() !== 'svg' || doc.getElementsByTagName('parsererror').length) return null;
	const walk = (el: Element) => {
		for (const child of Array.from(el.children)) {
			if (DROP_TAGS.has(child.nodeName.toLowerCase())) child.remove();
			else walk(child);
		}
		for (const attr of Array.from(el.attributes)) {
			const name = attr.name.toLowerCase();
			if (name.startsWith('on') || name === 'href' || name === 'xlink:href' || name === 'style') {
				el.removeAttribute(attr.name);
			}
		}
	};
	walk(svg);
	svg.setAttribute('aria-hidden', 'true');
	svg.setAttribute('focusable', 'false');
	return new XMLSerializer().serializeToString(svg);
}
