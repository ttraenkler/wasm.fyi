<script lang="ts">
	import { GLORP_TIERS, glorpScore, type GlorpResult } from '$lib/api/glorp-results';

	let { row, breakdown = false }: { row: GlorpResult; breakdown?: boolean } = $props();
	const scores = $derived(GLORP_TIERS.map((tier) => ({
		tier, ...glorpScore(row.tiers[tier]),
		failures: Object.entries(row.tiers[tier]).filter(([outcome, count]) =>
			outcome !== 'pass' && outcome !== 'not-run' && count > 0)
	})));
</script>

<dl class="scores" aria-label="Glorp pass rates">
	{#each scores as score (score.tier)}
		<div class="tier">
			<dt class="small fg3">Wasm {score.tier}</dt>
			<dd class="mono pct" class:full={score.attempted > 0 && score.passed === score.attempted && score.unrun === 0}>{score.label}</dd>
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
		gap: 8px 12px;
		margin: 4px 0 0;
		padding-top: 8px;
		border-top: 1px solid var(--line);
	}
	.tier {
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: 2px;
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
	.full {
		color: var(--st-pass);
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
