/**
 * Tiny, safe markdown for descriptions (ui:enableMarkdownInDescription). All HTML in the source is escaped;
 * supported: paragraphs, line breaks, bullet (- or *) and numbered lists, **bold**, *italic* or _italic_, `code`,
 * [text](https://… | http://… | mailto:… | relative) links (opened in a new tab).
 */
const esc = (s: string) =>
	s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!);

function inline(s: string): string {
	let out = esc(s);
	const codes: string[] = [];
	out = out.replace(/`([^`]+)`/g, (_m, c) => {
		codes.push(`<code>${c}</code>`);
		return `\u0000${codes.length - 1}\u0000`;
	});
	out = out.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_m, text, href: string) => {
		const h = href.replace(/&amp;/g, '&');
		const safe = /^(https?:|mailto:|\/|#|\.)/i.test(h) && !/^\s*javascript:/i.test(h);
		return safe ? `<a href="${esc(h)}" target="_blank" rel="noopener noreferrer">${text}</a>` : text;
	});
	out = out.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/__(.+?)__/g, '<strong>$1</strong>');
	out = out.replace(/(^|[^*])\*(?!\s)(.+?)\*/g, '$1<em>$2</em>').replace(/(^|\W)_(?!\s)(.+?)_(?=\W|$)/g, '$1<em>$2</em>');
	out = out.replace(/\u0000(\d+)\u0000/g, (_m, i) => codes[Number(i)]);
	return out;
}

export function markdownToHtml(src: string): string {
	const blocks = String(src ?? '').replace(/\r\n?/g, '\n').split(/\n{2,}/);
	return blocks
		.map((block) => {
			const lines = block.split('\n').filter((l) => l.trim() !== '');
			if (!lines.length) return '';
			if (lines.every((l) => /^\s*[-*]\s+/.test(l))) {
				return `<ul>${lines.map((l) => `<li>${inline(l.replace(/^\s*[-*]\s+/, ''))}</li>`).join('')}</ul>`;
			}
			if (lines.every((l) => /^\s*\d+[.)]\s+/.test(l))) {
				return `<ol>${lines.map((l) => `<li>${inline(l.replace(/^\s*\d+[.)]\s+/, ''))}</li>`).join('')}</ol>`;
			}
			return `<p>${lines.map(inline).join('<br>')}</p>`;
		})
		.join('');
}
