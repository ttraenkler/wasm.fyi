<script lang="ts">
	import { GLORP_TIERS, glorpScore, type GlorpResult } from '$lib/api/glorp-results';

	let { row, breakdown = false }: { row: GlorpResult; breakdown?: boolean } = $props();

	/** Readable foreground heatmap color for a pass rate in [0, 1]: green (100%) → amber → red (0%). */
	function passTextColor(passed: number, total: number): string {
		if (total <= 0) return 'var(--fg3)';
		const r = Math.max(0, Math.min(1, passed / total));
		// Emphasize the top end (80%–100%) so 99.9%, 94.7%, 83.1% are visually distinct.
		const t = Math.pow(r, 3);
		const hue = 28 + 132 * t;
		return `oklch(0.78 0.14 ${hue.toFixed(1)})`;
	}

	/** Readable foreground heatmap color for failure counts: mild amber → strong red. */
	function failTextColor(n: number, max: number): string {
		if (n <= 0) return '';
		const s = Math.min(1, Math.sqrt(n / Math.max(1, max)));
		const hue = 75 - 47 * s;
		return `oklch(0.76 0.14 ${hue.toFixed(1)})`;
	}

	const scores = $derived(GLORP_TIERS.map((tier) => {
		const s = glorpScore(row.tiers[tier]);
		const failures = Object.fromEntries(
			Object.entries(row.tiers[tier]).filter(([outcome, count]) =>
				outcome !== 'pass' && outcome !== 'not-run' && count > 0)
		);
		return {
			tier,
			...s,
			color: s.attempted > 0 ? passTextColor(s.passed, s.attempted) : 'var(--fg3)',
			failures
		};
	}));

	const failureKinds = $derived.by(() => {
		const totals = new Map<string, number>();
		for (const s of scores) {
			for (const [k, n] of Object.entries(s.failures)) {
				totals.set(k, (totals.get(k) ?? 0) + n);
			}
		}
		return [...totals.entries()]
			.sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
			.map(([k]) => k);
	});

	const maxFailure = $derived(
		Math.max(1, ...scores.flatMap((s) => Object.values(s.failures)))
	);

	const kindLabel = (k: string) => k.replaceAll('-', ' ');
</script>

<dl class="tiles scores" aria-label="Glorp pass rates">
	{#each scores as score (score.tier)}
		<div class="tier">
			<dt class="small fg3">Wasm {score.tier}</dt>
			<dd class="mono pct" style:color={score.color}>{score.label}</dd>
			{#if score.attempted}
				<dd class="mono micro fg3">{score.passed.toLocaleString('en-US')}/{score.attempted.toLocaleString('en-US')}</dd>
			{/if}
			{#if score.unrun}<dd class="mono micro fg3">{score.unrun.toLocaleString('en-US')} unrun</dd>{/if}
		</div>
	{/each}
</dl>
{#if breakdown && failureKinds.length}
	<details class="small">
		<summary class="fg2">Failure breakdown</summary>
		<div class="fb-wrap">
			<table class="fb-tbl">
				<thead>
					<tr>
						<th class="fb-stick">Tier</th>
						{#each failureKinds as kind (kind)}
							<th class="r">{kindLabel(kind)}</th>
						{/each}
					</tr>
				</thead>
				<tbody>
					{#each scores as score (score.tier)}
						<tr>
							<th class="fb-stick" scope="row">Wasm {score.tier}</th>
							{#each failureKinds as kind (kind)}
								{@const n = score.failures[kind] ?? 0}
								<td
									class="mono r"
									class:fg3={n === 0}
									style:color={n > 0 ? failTextColor(n, maxFailure) : undefined}
								>
									{n > 0 ? n.toLocaleString('en-US') : '—'}
								</td>
							{/each}
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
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
	.fb-wrap {
		margin-top: 6px;
		overflow-x: auto;
		border: 1px solid var(--line);
	}
	.fb-tbl {
		width: 100%;
		border-collapse: collapse;
		font-size: 11px;
	}
	.fb-tbl th,
	.fb-tbl td {
		padding: 4px 8px;
		border-bottom: 1px solid var(--line);
		white-space: nowrap;
	}
	.fb-tbl tbody tr:last-child th,
	.fb-tbl tbody tr:last-child td {
		border-bottom: 0;
	}
	.fb-tbl thead th {
		font-weight: 500;
		color: var(--fg3);
		background: var(--bg2);
		text-transform: capitalize;
	}
	.fb-tbl tbody th {
		font-weight: 500;
		color: var(--fg);
		text-align: left;
		background: var(--bg);
	}
	.fb-stick {
		position: sticky;
		left: 0;
		z-index: 1;
		border-right: 1px solid var(--line);
	}
	.r {
		text-align: right;
	}
</style>
