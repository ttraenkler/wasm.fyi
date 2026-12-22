<script lang="ts">
	import { GLORP_TIERS, glorpScore, type GlorpResult } from '$lib/api/glorp-results';
	import { heatPassRate } from '$lib/heat';

	let { row, breakdown = false }: { row: GlorpResult; breakdown?: boolean } = $props();
	const scores = $derived(GLORP_TIERS.map((tier) => {
		const s = glorpScore(row.tiers[tier]);
		return {
			tier,
			...s,
			bg: s.attempted > 0 ? heatPassRate(s.passed, s.attempted) : 'transparent',
			failures: Object.entries(row.tiers[tier]).filter(([outcome, count]) =>
				outcome !== 'pass' && outcome !== 'not-run' && count > 0)
		};
	}));
</script>

<dl class="tiles scores" aria-label="Glorp pass rates">
	{#each scores as score (score.tier)}
		<div class="tier" style:background={score.bg}>
			<dt class="small fg3">Wasm {score.tier}</dt>
			<dd class="mono pct">{score.label}</dd>
			{#if score.attempted}
				<dd class="mono micro fg3">{score.passed.toLocaleString('en-US')}/{score.attempted.toLocaleString('en-US')}</dd>
			{/if}
			{#if score.unrun}<dd class="mono micro fg3">{score.unrun.toLocaleString('en-US')} unrun</dd>{/if}
		</div>
	{/each}
</dl>
{#if breakdown && scores.some((score) => score.failures.length)}
	<details class="small">
		<summary class="fg2">Failure breakdown</summary>
		{#each scores.filter((score) => score.failures.length) as score (score.tier)}
			<p class="fg2"><strong class="fg">Wasm {score.tier}</strong> · {score.failures.map(([kind, n]) => `${n.toLocaleString('en-US')} ${kind.replaceAll('-', ' ')}`).join(' · ')}</p>
		{/each}
	</details>
{/if}

<style>
	.scores {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		margin: 4px 0 0;
	}
	.tier {
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 2px;
		padding: 6px 8px;
	}
	dt {
		font-size: 11px;
		line-height: 1.2;
	}
	dd {
		margin: 0;
		line-height: 1.25;
	}
	.pct {
		font-size: 13px;
		font-weight: 500;
		color: var(--fg);
	}
	details {
		margin-top: 6px;
		padding-top: 6px;
		border-top: 1px solid var(--line);
	}
	summary {
		cursor: pointer;
	}
	details p {
		margin: 4px 0 0;
	}
</style>
