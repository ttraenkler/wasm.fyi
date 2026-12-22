<script lang="ts">
	import { GLORP_TIERS, glorpScore, type GlorpResult } from '$lib/api/glorp-results';

	let { row, breakdown = false }: { row: GlorpResult; breakdown?: boolean } = $props();
	const scores = $derived(GLORP_TIERS.map((tier) => ({
		tier, ...glorpScore(row.tiers[tier]),
		failures: Object.entries(row.tiers[tier]).filter(([outcome, count]) =>
			outcome !== 'pass' && outcome !== 'not-run' && count > 0)
	})));
</script>

<div class="scores" role="group" aria-label="Glorp pass rates">
	{#each scores as score (score.tier)}
		<div class="tier">
			<span class="small fg3">Wasm {score.tier}</span>
			<strong class="mono" class:full={score.attempted > 0 && score.passed === score.attempted && score.unrun === 0}>{score.label}</strong>
			{#if score.attempted}
				<span class="small fg3">{score.passed.toLocaleString('en-US')}/{score.attempted.toLocaleString('en-US')} passed</span>
			{/if}
			{#if score.unrun}<span class="small fg3">{score.unrun.toLocaleString('en-US')} unrun</span>{/if}
		</div>
	{/each}
</div>
{#if breakdown && scores.some((score) => score.failures.length)}
	<details class="small">
		<summary>Failure breakdown</summary>
		{#each scores.filter((score) => score.failures.length) as score (score.tier)}
			<p><strong>Wasm {score.tier}</strong> · {score.failures.map(([kind, n]) => `${n.toLocaleString('en-US')} ${kind.replaceAll('-', ' ')}`).join(' · ')}</p>
		{/each}
	</details>
{/if}

<style>
	.scores { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 0.35rem; }
	.tier { min-width: 0; display: grid; align-content: start; gap: 0.15rem; border: 1px solid var(--line); border-radius: 5px; padding: 0.45rem; }
	.full { color: var(--st-pass); }
	details { margin-top: 0.45rem; }
	summary { cursor: pointer; }
	details p { margin: 0.35rem 0; }
</style>
