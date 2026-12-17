<script lang="ts">
	import { tipCard, tipWho } from '$lib/tip';
 import { configVersion } from '$lib/data/runtimes';
	import type { Cfg } from '$lib/data/types';
	import { ui } from '$lib/state.svelte';
	import { viewData } from '$lib/view-data';
	import VersionLink from './VersionLink.svelte';
	import Swatch from './Swatch.svelte';

	/**
	 * Runtime name with its backend. With `profile`, the label is a button that
	 * opens the runtime profile drawer.
	 */
	let {
		c,
		profile = false,
		mono = false,
		ver = false,
		bold = false,
		size = 8,
		tip
	}: { c: Cfg; profile?: boolean; mono?: boolean; ver?: boolean; bold?: boolean; size?: number; tip?: string } = $props();

	const defaultTip = $derived(tipCard({ who: tipWho(c, configVersion(ui.machine,c.id)), note: c.kind, action: 'open runtime profile' }));
	const confWarn = $derived.by(() => {
		const sc = viewData.hosts[ui.machine]?.configurations[c.id]?.scorp;
		if (!sc || sc.confidence == null) return null;
		if (sc.tier === 'investigate' || sc.confidence < 65) {
			return {
				color: sc.confidence < 50 ? 'var(--st-fail, #e5534b)' : 'var(--warn, #e5a00d)',
				tip: `Low holdout confidence: ${Math.round(sc.confidence)}% (${sc.tier || 'investigate'})`
			};
		}
		return null;
	});
</script>

<span class="label">
{#if profile}
	<button class="rl" onclick={() => ui.openProfile(c.rt, c.id)} data-tip={tip} data-tip-card={tip ? undefined : defaultTip}>
		<Swatch marker={c} {size} />
		<span class:bold>{c.rt}</span>
		<span class="be" class:mono>{c.be}</span>
		{#if confWarn}<span class="conf-warn" style:color={confWarn.color} title={confWarn.tip} aria-label={confWarn.tip}>⚠</span>{/if}
	</button>
{:else}
	<span class="rl" data-tip={tip}>
		<Swatch marker={c} {size} />
		<span class:bold>{c.rt}</span>
		<span class="be" class:mono>{c.be}</span>
		{#if confWarn}<span class="conf-warn" style:color={confWarn.color} data-tip={confWarn.tip} aria-label={confWarn.tip}>⚠</span>{/if}
	</span>
{/if}
{#if ver}<VersionLink id={c.id} />{/if}
</span>

<style>
 .label{display:inline-flex;align-items:center;gap:8px}
	.rl {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		white-space: nowrap;
		min-width: 0;
	}
	.be {
		color: var(--fg3);
		font-size: 11px;
	}
	.mono {
		font-family: var(--mono);
	}
	.bold {
		font-weight: 500;
	}
	.conf-warn {
		font-size: 11px;
		line-height: 1;
		flex-shrink: 0;
	}
	/* Phones: the version sits under the name instead of squeezing beside it. */
	@media (max-width: 720px) {
		.label {
			flex-direction: column;
			align-items: flex-start;
			gap: 1px;
			min-width: 0;
			max-width: 100%;
		}
	}
</style>
