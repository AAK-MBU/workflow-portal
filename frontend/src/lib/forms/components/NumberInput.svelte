<!--
  number (B.4.3): Danish entry as in B.9 ("12.500,75"), formData is always a number (never text).
  Only digits, one decimal comma and (if allowed) a leading minus can be typed (K5.4). Also used for Spiff's
  formattedNumber widget (`decimals`, `currency`).
-->
<script lang="ts">
	import { formatDanishNumber, parseDanishNumber, sanitizeNumberInput, type NumberFormat } from '../core/number';
	import type { Json } from '../core/utils';

	interface Props {
		id: string;
		value: Json;
		integer: boolean;
		allowNegative: boolean;
		decimals?: number;
		currency?: string;
		placeholder?: string;
		readonly: boolean;
		disabled: boolean;
		invalid: boolean;
		required: boolean;
		describedBy?: string;
		onchange: (v: number | undefined) => void;
	}

	let {
		id,
		value,
		integer,
		allowNegative,
		decimals,
		currency,
		placeholder,
		readonly,
		disabled,
		invalid,
		required,
		describedBy,
		onchange
	}: Props = $props();

	const fmt = $derived<NumberFormat>({ integer, decimals, allowNegative });
	let text = $state('');
	let focused = $state(false);

	// Follow value changes from outside (new formData, defaults) without fighting the user's typing.
	$effect.pre(() => {
		const v = value;
		const f = fmt;
		if (!focused || parseDanishNumber(text) !== v) {
			text = typeof v === 'number' ? formatDanishNumber(v, focused ? { ...f, decimals: undefined } : f) : v == null ? '' : String(v);
		}
	});

	function onInput(e: Event & { currentTarget: HTMLInputElement }) {
		const el = e.currentTarget;
		const raw = el.value;
		const pos = el.selectionStart ?? raw.length;
		const sig = (ch: string) => /[\d,]/.test(ch);
		const before = [...raw.slice(0, pos)].filter(sig).length;
		const clean = sanitizeNumberInput(raw, fmt);
		text = clean;
		el.value = clean;
		// keep the caret after the same digit
		let seen = 0;
		let at = clean.startsWith('-') ? 1 : 0;
		for (; at < clean.length && seen < before; at++) if (sig(clean[at])) seen++;
		try {
			el.setSelectionRange(at, at);
		} catch {
			/* not focusable in this environment */
		}
		onchange(parseDanishNumber(clean));
	}
</script>

<div class="pov-affix" class:pov-affix--suffix={!!currency}>
	<input
		{id}
		type="text"
		class="pov-input pov-input--number"
		inputmode={integer || decimals === 0 ? 'numeric' : 'decimal'}
		autocomplete="off"
		{placeholder}
		{readonly}
		{disabled}
		aria-invalid={invalid || undefined}
		aria-required={required || undefined}
		aria-describedby={describedBy}
		value={text}
		oninput={onInput}
		onfocus={() => (focused = true)}
		onblur={() => {
			focused = false;
			if (typeof value === 'number') text = formatDanishNumber(value, fmt);
		}}
	/>
	{#if currency}<span class="pov-affix__suffix">{currency}</span>{/if}
</div>
