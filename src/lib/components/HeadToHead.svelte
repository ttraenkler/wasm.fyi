<script lang="ts">
	/** Head-to-head runtime comparison: phase speedups, memory delta, feature diff, and Markdown citation export. */
	import { browser } from '$app/environment';
	import { page } from '$app/state';
	import Select from './Select.svelte';
	import Swatch from './Swatch.svelte';
	import { getAdapter, declaredFeature } from '$lib/data/adapters';
	import { FEATURE_ROWS } from '$lib/data/features';
	import { CFG, MACH, configVersion } from '$lib/data/runtimes';
	import type { CfgId } from '$lib/data/types';
	import { fmtU } from '$lib/format';
	import { heatDiverge } from '$lib/heat';
	import { siteHref } from '$lib/links';
	import { absOf, combinedLatency, correctnessWorkloadCount, cov, isVisible } from '$lib/model';
	import { ui } from '$lib/state.svelte';
	import { supportOf } from '$lib/support';
	import { datasetView } from '$lib/api/view.svelte';

	const available = $derived(CFG.filter((c) => isVisible(ui.scope, c)));
	const cfgById = $derived(new Map(available.map((c) => [c.id, c])));
	const pickerOptions = $derived<[CfgId, string][]>(available.map((c) => [c.id, `${c.rt} (${c.be})`]));

	let idA = $state<CfgId | ''>('');
	let idB = $state<CfgId | ''>('');
	let copied = $state(false);

	// Initialize from ?a=&b= query params or iconic defaults (wasmtime cranelift vs v8 turbofan).
	$effect(() => {
		const list = available;
		if (!list.length) return;
		const sp = browser ? page.url.searchParams : null;
		const qa = sp?.get('a') || '';
		const qb = sp?.get('b') || '';
		const resolve = (q: string) => list.find((c) => c.id === q || c.rt === q || `${c.rt}-${c.be}` === q)?.id;
		const pickDefault = (prefs: string[], exclude?: string) => {
			for (const p of prefs) {
				const hit = list.find((c) => c.id !== exclude && (c.id === p || `${c.rt}-${c.be}` === p || c.rt === p));
				if (hit) return hit.id;
			}
			return list.find((c) => c.id !== exclude)?.id ?? list[0].id;
		};
		if (!idA || !list.some((c) => c.id === idA)) {
			idA = resolve(qa) ?? pickDefault(['wasmtime-cranelift', 'wasmtime', 'v8-turbofan', 'v8']);
		}
		if (!idB || !list.some((c) => c.id === idB) || idB === idA) {
			idB = resolve(qb) ?? pickDefault(['v8-turbofan', 'v8', 'wasmer-llvm', 'wavm'], idA);
		}
	});

	const cfgA = $derived(available.find((c) => c.id === idA) ?? available[0]);
	const cfgB = $derived(available.find((c) => c.id === idB) ?? available[1] ?? available[0]);
	const adA = $derived(cfgA ? getAdapter(cfgA.rt) : undefined);
	const adB = $derived(cfgB ? getAdapter(cfgB.rt) : undefined);

	function swap() {
		const t = idA;
		idA = idB;
		idB = t;
	}

	const phases = $derived.by(() => {
		if (!cfgA || !cfgB) return [];
		const s = ui.scope;
		const defs: { label: string; unit: 'ms' | 'MiB'; get: (id: CfgId) => number | null }[] = [
			{ label: 'Compilation', unit: 'ms', get: (id) => absOf(s, 'lat', id, 0)?.v ?? null },
			{ label: 'Instantiation', unit: 'ms', get: (id) => absOf(s, 'lat', id, 1)?.v ?? null },
			{ label: 'Startup (compile + inst)', unit: 'ms', get: (id) => combinedLatency(s, CFG.find((x) => x.id === id)!, [0, 1])?.total ?? null },
			{ label: 'First call', unit: 'ms', get: (id) => absOf(s, 'lat', id, 2)?.v ?? null },
			{ label: 'Steady execution', unit: 'ms', get: (id) => absOf(s, 'lat', id, 3)?.v ?? null },
			{ label: 'End-to-end', unit: 'ms', get: (id) => combinedLatency(s, CFG.find((x) => x.id === id)!, [0, 1, 2, 3])?.total ?? null },
			{ label: 'Peak RSS', unit: 'MiB', get: (id) => absOf(s, 'mem', id, 2)?.v ?? absOf(s, 'mem', id, 3)?.v ?? null }
		];
		return defs.map((d) => {
			const va = d.get(cfgA.id);
			const vb = d.get(cfgB.id);
			const both = va != null && vb != null && va > 0 && vb > 0;
			const ratio = both ? vb! / va! : null;
			const logR = ratio ? Math.log2(ratio) : 0;
			let verdict = '—';
			let bg = 'transparent';
			if (ratio != null) {
				if (Math.abs(logR) < 0.05) {
					verdict = 'tied';
				} else if (ratio > 1) {
					verdict = `${cfgA.rt} ${ratio.toFixed(2)}× ${d.unit === 'MiB' ? 'smaller' : 'faster'}`;
					bg = heatDiverge(-Math.min(1, Math.abs(logR) / 2));
				} else {
					verdict = `${cfgB.rt} ${(1 / ratio).toFixed(2)}× ${d.unit === 'MiB' ? 'smaller' : 'faster'}`;
					bg = heatDiverge(Math.min(1, Math.abs(logR) / 2));
				}
			}
			return {
				label: d.label,
				aText: va != null ? fmtU(va, d.unit) : '—',
				bText: vb != null ? fmtU(vb, d.unit) : '—',
				verdict,
				bg
			};
		});
	});

	const totalWL = $derived(correctnessWorkloadCount(ui.scope));
	const corrA = $derived(cfgA ? cov(cfgA.id, ui.scope)[0] : 0);
	const corrB = $derived(cfgB ? cov(cfgB.id, ui.scope)[0] : 0);

	const featureDiff = $derived.by(() => {
		if (!cfgA || !cfgB) return { onlyA: [], onlyB: [], both: 0 };
		const has = (rt: string, f: (typeof FEATURE_ROWS)[number]) => {
			const code = supportOf(rt, f, ui.scope);
			if (code === 'y' || code === 'f') return true;
			const d = declaredFeature(rt, f.id);
			return d?.status === 'default' || d?.status === 'flag' || d?.status === 'plugin';
		};
		const onlyA: string[] = [];
		const onlyB: string[] = [];
		let both = 0;
		for (const f of FEATURE_ROWS) {
			const a = has(cfgA.rt, f);
			const b = has(cfgB.rt, f);
			if (a && b) both++;
			else if (a) onlyA.push(f.name);
			else if (b) onlyB.push(f.name);
		}
		return { onlyA, onlyB, both };
	});

	async function copyMarkdown() {
		if (!cfgA || !cfgB) return;
		const host = MACH[ui.machine]?.l || ui.machine;
		const rev = datasetView.revision ? ` (rev \`${datasetView.revision.slice(0, 12)}\`)` : '';
		const lines = [
			`### ${cfgA.rt} (${cfgA.be}) vs ${cfgB.rt} (${cfgB.be}) — ${host}${rev}`,
			'',
			`| Metric | ${cfgA.rt} ${cfgA.be} | ${cfgB.rt} ${cfgB.be} | Comparison |`,
			`|---|---:|---:|---|`,
			...phases.map((p) => `| ${p.label} | ${p.aText} | ${p.bText} | ${p.verdict} |`),
			`| Correctness | ${corrA}/${totalWL} | ${corrB}/${totalWL} | — |`,
			'',
			`Source: https://wasm.fyi/compare?a=${encodeURIComponent(cfgA.id)}&b=${encodeURIComponent(cfgB.id)}`
		];
		try {
			await navigator.clipboard.writeText(lines.join('\n'));
			copied = true;
			setTimeout(() => (copied = false), 1800);
		} catch {}
	}
</script>

{#if cfgA && cfgB}
	<section class="h2h" aria-labelledby="h2h-title">
		<div class="hbar">
			<h2 id="h2h-title">Head-to-head</h2>
			<div class="pickers">
				<Select options={pickerOptions} value={cfgA.id} onselect={(v) => (idA = v)} label="First runtime" mono>
					{#snippet icon(id)}
						{@const c = cfgById.get(id)}
						{#if c}<Swatch marker={c} size={8} />{/if}
					{/snippet}
				</Select>
				<button class="swap mono" onclick={swap} aria-label="Swap runtimes" data-tip="Swap A and B">⇄</button>
				<Select options={pickerOptions} value={cfgB.id} onselect={(v) => (idB = v)} label="Second runtime" mono>
					{#snippet icon(id)}
						{@const c = cfgById.get(id)}
						{#if c}<Swatch marker={c} size={8} />{/if}
					{/snippet}
				</Select>
				<button class="copy mono" onclick={copyMarkdown}>
					{copied ? '✓ Copied Markdown' : 'Copy Markdown'}
				</button>
			</div>
		</div>

		<div class="hgrid">
			<div class="hcard">
				<table class="t">
					<thead>
						<tr>
							<th>Metric</th>
							<th class="r">
								<a class="rlink" href={siteHref(`/runtimes/${cfgA.rt}`)}><Swatch marker={cfgA} size={7} /> {cfgA.rt} <span class="fg3">{cfgA.be}</span></a>
							</th>
							<th class="r">
								<a class="rlink" href={siteHref(`/runtimes/${cfgB.rt}`)}><Swatch marker={cfgB} size={7} /> {cfgB.rt} <span class="fg3">{cfgB.be}</span></a>
							</th>
							<th class="r">Delta</th>
						</tr>
					</thead>
					<tbody>
						{#each phases as p (p.label)}
							<tr>
								<td>{p.label}</td>
								<td class="r mono">{p.aText}</td>
								<td class="r mono">{p.bText}</td>
								<td class="r mono verdict" style:background={p.bg}>{p.verdict}</td>
							</tr>
						{/each}
						<tr>
							<td>Correctness</td>
							<td class="r mono">{corrA}/{totalWL}</td>
							<td class="r mono">{corrB}/{totalWL}</td>
							<td class="r mono fg3">{corrA === corrB ? 'tied' : corrA > corrB ? `${cfgA.rt} +${corrA - corrB}` : `${cfgB.rt} +${corrB - corrA}`}</td>
						</tr>
					</tbody>
				</table>
			</div>

			<div class="hcard meta">
				<div class="mblock">
					<span class="kicker">Profile</span>
					<dl class="mdiff small">
						<dt>Language</dt><dd>{adA?.language || '—'} vs {adB?.language || '—'}</dd>
						<dt>License</dt><dd>{adA?.license || '—'} vs {adB?.license || '—'}</dd>
						<dt>Version</dt><dd class="mono">{configVersion(ui.machine, cfgA.id)} vs {configVersion(ui.machine, cfgB.id)}</dd>
					</dl>
				</div>
				<div class="mblock">
					<span class="kicker">Feature diff ({featureDiff.both} shared)</span>
					<div class="fdiff small">
						<div>
							<strong class="fg">Only {cfgA.rt} ({featureDiff.onlyA.length}):</strong>
							<span class="fg2">{featureDiff.onlyA.length ? featureDiff.onlyA.join(', ') : 'None'}</span>
						</div>
						<div>
							<strong class="fg">Only {cfgB.rt} ({featureDiff.onlyB.length}):</strong>
							<span class="fg2">{featureDiff.onlyB.length ? featureDiff.onlyB.join(', ') : 'None'}</span>
						</div>
					</div>
				</div>
			</div>
		</div>
	</section>
{/if}

<style>
	.h2h {
		display: flex;
		flex-direction: column;
		gap: 10px;
	}
	.hbar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 8px 14px;
	}
	h2 {
		font-size: 14px;
		font-weight: 600;
	}
	.pickers {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px;
	}
	.swap,
	.copy {
		padding: 3px 9px;
		font-size: 12px;
		border: 1px solid var(--line2);
		background: var(--bg2);
		color: var(--fg2);
	}
	.swap:hover,
	.copy:hover {
		color: var(--fg);
		border-color: var(--fg3);
	}
	.hgrid {
		display: grid;
		grid-template-columns: minmax(0, 1.4fr) minmax(260px, 1fr);
		gap: 10px;
	}
	@media (max-width: 900px) {
		.hgrid {
			grid-template-columns: 1fr;
		}
	}
	.hcard {
		border: 1px solid var(--line);
		background: var(--bg2);
		overflow-x: auto;
	}
	.hcard.meta {
		padding: 12px 14px;
		display: flex;
		flex-direction: column;
		gap: 14px;
	}
	.rlink {
		display: inline-flex;
		align-items: center;
		gap: 5px;
		color: var(--fg);
		text-decoration: none;
	}
	.rlink:hover {
		text-decoration: underline;
	}
	.verdict {
		color: var(--fg);
	}
	.mblock {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.mdiff {
		display: grid;
		grid-template-columns: auto 1fr;
		gap: 4px 12px;
		margin: 0;
	}
	.mdiff dt {
		color: var(--fg3);
	}
	.mdiff dd {
		margin: 0;
		color: var(--fg);
		text-align: right;
	}
	.fdiff {
		display: flex;
		flex-direction: column;
		gap: 6px;
		line-height: 1.45;
	}
	.fg {
		color: var(--fg);
	}
</style>
