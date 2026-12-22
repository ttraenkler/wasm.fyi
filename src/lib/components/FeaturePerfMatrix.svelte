<script lang="ts">
	import { onMount } from 'svelte';
	import { FEATURE_ROWS } from '$lib/data/features';
	import { FEATURE_CFG, isLazyCompile, LAZY_COMPILE_NOTE } from '$lib/data/runtimes';
	import type { Cfg } from '$lib/data/types';
	import { fmtU, fmtUGroup } from '$lib/format';
	import { heatFields } from '$lib/heat';
	import { ui } from '$lib/state.svelte';
	import { rankRows, tipCard, tipWho } from '$lib/tip';
	import MatrixGroupRow from './MatrixGroupRow.svelte';
	import MatrixTable, { type MatrixCol } from './MatrixTable.svelte';
	import Seg from './Seg.svelte';

	interface WorkloadMeta {
		id: string;
		name: string;
		kind: string;
		description?: string;
		bytes: number;
	}
	interface FeatureGroup {
		id: string;
		name: string;
		spec: string;
		workloads: WorkloadMeta[];
	}
	interface WorkloadCell {
		status: string;
		steady_ms?: number;
		compile_ms?: number;
	}
	interface FeatureSummaryCell {
		passed: number;
		total: number;
		steady_ms?: number;
		workloads: Record<string, WorkloadCell>;
	}
	interface EngineRow {
		id: string;
		engine: string;
		backend: string;
		version: string;
		passed: number;
		total: number;
		features: Record<string, FeatureSummaryCell>;
	}
	interface FeaturePerfPayload {
		machine: string;
		features: FeatureGroup[];
		engines: EngineRow[];
	}

	type MetricMode = 'steady' | 'compile';
	type KindFilter = 'all' | 'instruction-stress' | 'real-world-kernel';
	type TierFilter = 'all' | 'Wasm 2.0' | 'Wasm 3.0' | 'Proposals';

	const METRIC_OPTS: [MetricMode, string][] = [
		['steady', 'Steady execution'],
		['compile', 'Module load']
	];
	const KIND_OPTS: [KindFilter, string][] = [
		['all', 'All kinds'],
		['instruction-stress', 'Stress'],
		['real-world-kernel', 'Real-world']
	];
	const TIER_OPTS: [TierFilter, string][] = [
		['all', 'All tiers'],
		['Wasm 2.0', 'Wasm 2.0'],
		['Wasm 3.0', 'Wasm 3.0'],
		['Proposals', 'Proposals']
	];

	const MACHINE_TO_PLATFORM: Record<string, string> = {
		m1: 'darwin-arm64',
		m2: 'linux-amd64-5950x',
		m3: 'linux-amd64-5950x'
	};
	const FEATURE_META = new Map(FEATURE_ROWS.map((f) => [f.id, f]));

	let payload = $state<FeaturePerfPayload | null>(null);
	let loading = $state(true);
	let metric = $state<MetricMode>('steady');
	let kindFilter = $state<KindFilter>('all');
	let tierFilter = $state<TierFilter>('all');
	let expanded = $state<Record<string, boolean>>({});
	let sortBy = $state<{ id: string; dir: 1 | -1 } | null>(null);
	let lastPlatform = '';

	async function load(machine: string) {
		const platform = MACHINE_TO_PLATFORM[machine] || 'darwin-arm64';
		if (platform === lastPlatform && payload) return;
		lastPlatform = platform;
		loading = true;
		try {
			const res = await fetch(`/api/feature-perf?platform=${encodeURIComponent(platform)}`);
			if (res.ok) {
				payload = (await res.json()) as FeaturePerfPayload;
			}
		} catch {
			// Live API unavailable during static-only preview.
		} finally {
			loading = false;
		}
	}

	onMount(() => {
		void load(ui.machine);
	});

	$effect(() => {
		void load(ui.machine);
	});

	function tierOf(spec: string): Exclude<TierFilter, 'all'> {
		if (spec.startsWith('Wasm 2.0')) return 'Wasm 2.0';
		if (spec.startsWith('Wasm 3.0')) return 'Wasm 3.0';
		return 'Proposals';
	}

	function averageValues(vals: number[]): number | null {
		if (!vals.length) return null;
		if (ui.average === 'mean') return vals.reduce((a, b) => a + b, 0) / vals.length;
		return Math.exp(vals.reduce((a, b) => a + Math.log(b), 0) / vals.length);
	}

	// Match API engine rows against FEATURE_CFG so top-bar scope filters, swatches,
	// engine order, and drag-to-reorder stay 100% synced with the Spec Support matrix.
	type MatchedCol = MatrixCol & { cfg?: Cfg; row: EngineRow; lazy: boolean };

	const engineLookup = $derived.by(() => {
		const byId = new Map<string, EngineRow>();
		const byPair = new Map<string, EngineRow>();
		for (const e of payload?.engines ?? []) {
			byId.set(e.id.toLowerCase(), e);
			byPair.set(`${e.engine.toLowerCase()}|${e.backend.toLowerCase()}`, e);
			// Handle gcc/cc alias for w2c2 and wasm2c
			if (e.backend === 'cc') byPair.set(`${e.engine.toLowerCase()}|gcc`, e);
		}
		return { byId, byPair };
	});

	const cols = $derived.by((): MatchedCol[] => {
		if (!payload) return [];
		const out: MatchedCol[] = [];
		const used = new Set<string>();
		for (const c of FEATURE_CFG) {
			if (ui.scope.hide[c.id]) continue;
			const be = (c.be || c.label || '').toLowerCase();
			const rt = c.rt.toLowerCase();
			const row =
				engineLookup.byPair.get(`${rt}|${be}`) ??
				engineLookup.byId.get(`${rt}-${be}`) ??
				engineLookup.byId.get(`${rt}-${(c.label || '').toLowerCase()}`);
			if (!row || row.passed <= 0 || used.has(row.id)) continue;
			used.add(row.id);
			out.push({
				id: c.id,
				rt: c.rt,
				be: c.be,
				col: c.col,
				hollow: c.hollow,
				pattern: c.pattern,
				cfg: c,
				row,
				lazy: isLazyCompile(c),
				tip: `${c.rt} ${c.be} · ${row.passed}/${row.total} passed · Click to sort · drag to move`
			});
		}
		return out;
	});

	function workloadMetric(e: EngineRow, fid: string, wid: string): { status: string; v: number | null } {
		const wc = e.features[fid]?.workloads[wid];
		if (!wc) return { status: 'missing', v: null };
		if (wc.status !== 'ok') return { status: wc.status, v: null };
		const v = metric === 'compile' ? wc.compile_ms ?? null : wc.steady_ms ?? null;
		return { status: 'ok', v: v != null && v > 0 ? v : null };
	}

	const sortClick = (id: string) => {
		sortBy = sortBy && sortBy.id === id ? (sortBy.dir > 0 ? { id, dir: -1 } : null) : { id, dir: 1 };
	};

	const grouped = $derived.by(() => {
		if (!payload) return [];
		const q = ui.q.trim().toLowerCase();
		const tiers: Exclude<TierFilter, 'all'>[] = ['Wasm 2.0', 'Wasm 3.0', 'Proposals'];
		const activeTiers = tierFilter === 'all' ? tiers : [tierFilter];

		return activeTiers
			.map((tier) => {
				let features = payload!.features
					.filter((g) => tierOf(g.spec) === tier)
					.map((g) => {
						const meta = FEATURE_META.get(g.id);
						const label = meta?.name ?? g.name;
						const featureMatchesQ =
							!q ||
							g.id.toLowerCase().includes(q) ||
							label.toLowerCase().includes(q) ||
							tier.toLowerCase().includes(q);
						const workloads = g.workloads.filter((wl) => {
							if (kindFilter !== 'all' && wl.kind !== kindFilter) return false;
							if (featureMatchesQ) return true;
							return (
								wl.id.toLowerCase().includes(q) ||
								wl.name.toLowerCase().includes(q) ||
								(wl.description || '').toLowerCase().includes(q)
							);
						});
						if (!workloads.length) return null;

						// Per-engine feature aggregate over filtered workloads
						const perCol = cols.map((col) => {
							let passed = 0;
							const vals: number[] = [];
							for (const wl of workloads) {
								const m = workloadMetric(col.row, g.id, wl.id);
								if (m.status === 'ok' && m.v != null) {
									passed++;
									vals.push(m.v);
								}
							}
							const full = passed === workloads.length && workloads.length > 0;
							const avg = full ? averageValues(vals) : null;
							return { passed, total: workloads.length, full, avg };
						});

						const heatVals = perCol.map((x, k) => (metric === 'compile' && cols[k].lazy ? null : x.avg));
						const formatted = fmtUGroup(
							perCol.map((x) => x.avg),
							'ms'
						);
						const colors = heatFields(heatVals);
						const names = cols.map((c) => `${c.rt} ${c.be}`);
						const ranks = rankRows(heatVals, names, (v) => fmtU(v, 'ms'), 'fastest');

						const cells = cols.map((col, k) => {
							const pc = perCol[k];
							const lazy = metric === 'compile' && col.lazy;
							const text = pc.avg != null ? `~${formatted[k]}` : pc.passed > 0 ? `${pc.passed}/${pc.total}` : '—';
							const bg = lazy || pc.avg == null ? 'transparent' : colors[k];
							const color = pc.avg != null ? (lazy ? 'var(--fg2)' : 'var(--fg)') : pc.passed > 0 ? 'var(--fg2)' : 'var(--fg3)';
							const tip = tipCard({
								kicker: `${label} · ${tier}`,
								who: col.cfg ? tipWho(col.cfg) : { rt: col.rt, be: col.be, col: col.col, hollow: col.hollow, ver: col.row.version },
								value: pc.avg != null ? `~${fmtU(pc.avg, 'ms')}` : pc.passed > 0 ? `${pc.passed}/${pc.total} passed` : 'unsupported',
								heat: bg === 'transparent' ? '' : bg,
								stats: ranks[k],
								note: lazy
									? LAZY_COMPILE_NOTE
									: pc.avg != null
										? `${ui.average === 'mean' ? 'Arithmetic' : 'Geometric'} mean ${metric === 'compile' ? 'module load' : 'steady execution'} across all ${pc.total} matching workloads.`
										: `${pc.passed} of ${pc.total} matching workloads passed.`
							});
							return { text, bg, color, lazy, avg: pc.avg, passed: pc.passed, tip };
						});

						// Expanded workload rows
						const workloadRows = workloads.map((wl) => {
							const wVals = cols.map((col) => workloadMetric(col.row, g.id, wl.id));
							const heatW = wVals.map((x, k) => (metric === 'compile' && cols[k].lazy ? null : x.v));
							const wFmt = fmtUGroup(
								wVals.map((x) => x.v),
								'ms'
							);
							const wColors = heatFields(heatW);
							const wRanks = rankRows(heatW, names, (v) => fmtU(v, 'ms'), 'fastest');
							const wCells = cols.map((col, k) => {
								const wm = wVals[k];
								const lazy = metric === 'compile' && col.lazy;
								const bg = lazy || wm.v == null ? 'transparent' : wColors[k];
								const color = wm.v != null ? (lazy ? 'var(--fg2)' : 'var(--fg)') : 'var(--fg3)';
								const text = wm.v != null ? wFmt[k] : '—';
								const tip = tipCard({
									kicker: `${wl.id} · ${wl.kind === 'instruction-stress' ? 'instruction stress' : 'real-world kernel'}`,
									who: col.cfg ? tipWho(col.cfg) : { rt: col.rt, be: col.be, col: col.col, hollow: col.hollow, ver: col.row.version },
									value: wm.v != null ? fmtU(wm.v, 'ms') : wm.status,
									heat: bg === 'transparent' ? '' : bg,
									stats: wRanks[k],
									note: lazy ? LAZY_COMPILE_NOTE : wl.description || ''
								});
								return { text, bg, color, lazy, tip };
							});
							return { wl, cells: wCells };
						});

						return { g, label, workloads, cells, workloadRows };
					})
					.filter((x): x is NonNullable<typeof x> => x != null);

				if (sortBy) {
					const idx = cols.findIndex((c) => c.id === sortBy!.id);
					if (idx >= 0) {
						const dir = sortBy.dir;
						features = [...features].sort((a, b) => {
							const av = a.cells[idx].avg;
							const bv = b.cells[idx].avg;
							if (av != null && bv != null) return (av - bv) * dir;
							if (av != null) return -1;
							if (bv != null) return 1;
							return (b.cells[idx].passed - a.cells[idx].passed) * dir;
						});
					}
				}

				const groupKey = 'fp:' + tier;
				const groupCells = cols.map((col, k) => {
					const fullVals = features.map((f) => f.cells[k].avg).filter((v): v is number => v != null);
					const fullCount = fullVals.length;
					const avg = fullCount === features.length && fullCount > 0 ? averageValues(fullVals) : null;
					return {
						text: avg != null ? `~${fmtU(avg, 'ms')}` : `${fullCount}/${features.length}`,
						tip: tipCard({
							title: tier,
							who: col.cfg ? tipWho(col.cfg) : { rt: col.rt, be: col.be, col: col.col, hollow: col.hollow, ver: col.row.version },
							value: avg != null ? `~${fmtU(avg, 'ms')}` : `${fullCount}/${features.length} features`,
							sub: avg != null ? `all ${features.length} features passed` : 'complete features'
						})
					};
				});

				return {
					tier,
					groupKey,
					open: !ui.collapsed[groupKey],
					features,
					cells: groupCells,
					workloadCount: features.reduce((s, f) => s + f.workloads.length, 0)
				};
			})
			.filter((t) => t.features.length > 0);
	});

	const shownFeatures = $derived(grouped.reduce((s, g) => s + g.features.length, 0));
	const shownWorkloads = $derived(grouped.reduce((s, g) => s + g.workloadCount, 0));
	const allExpanded = $derived(
		shownFeatures > 0 && grouped.every((t) => t.features.every((f) => expanded[f.g.id]))
	);

	function toggleAll() {
		const next = !allExpanded;
		const map: Record<string, boolean> = {};
		for (const t of grouped) {
			for (const f of t.features) map[f.g.id] = next;
		}
		expanded = map;
	}
</script>

{#if !loading && payload && payload.features.length > 0}
	<section class="fp-section" aria-labelledby="fp-heading">
		<div class="fp-head">
			<h2 id="fp-heading">Feature Performance</h2>
			<span class="small fg3 mono">
				{shownFeatures} features · {shownWorkloads} workloads · {cols.length} runtimes ({payload.machine})
			</span>
		</div>

		<div class="fp-controls">
			<Seg label="Metric" options={METRIC_OPTS} value={metric} onselect={(v) => (metric = v)} />
			<Seg label="Workload kind" options={KIND_OPTS} value={kindFilter} onselect={(v) => (kindFilter = v)} />
			<Seg label="Spec tier" options={TIER_OPTS} value={tierFilter} onselect={(v) => (tierFilter = v)} />
			<button class="fp-btn" onclick={toggleAll}>
				{allExpanded ? 'Collapse all' : 'Expand all'}
			</button>
		</div>

		<div class="phase-note">
			Per-feature {ui.average === 'mean' ? 'arithmetic' : 'geometric'} mean {metric === 'compile' ? 'module load (lazy compilers badged lazy and unranked)' : 'steady execution'} when all matching workloads pass; partial passes show <code>k/n</code>. Uses the top bar’s runtime filters, search, and engine order — click headers to sort, click any feature row to expand individual kernels.
		</div>

		<MatrixTable
			label="Feature"
			{cols}
			dragGroup="feature-cols"
			{sortBy}
			onsort={(c) => sortClick(c.id)}
			align="right"
			labelWidth="260px"
			skeleton={loading}
		>
			{#each grouped as t (t.tier)}
				<MatrixGroupRow
					name={t.tier}
					count="{t.features.length} features · {t.workloadCount} workloads"
					open={t.open}
					cells={t.cells}
					align="right"
					ontoggle={() => (ui.collapsed = { ...ui.collapsed, [t.groupKey]: t.open })}
				/>
				{#if t.open}
					{#each t.features as f (f.g.id)}
						<tr>
							<td class="stick item">
								<div class="item-line">
									<button
										class="corpus-toggle mono"
										aria-label="{expanded[f.g.id] ? 'Hide' : 'Show'} workloads for {f.label}"
										aria-expanded={!!expanded[f.g.id]}
										onclick={() => (expanded = { ...expanded, [f.g.id]: !expanded[f.g.id] })}
									>
										{expanded[f.g.id] ? '▾' : '▸'}
									</button>
									<button
										class="name-btn"
										onclick={() => (expanded = { ...expanded, [f.g.id]: !expanded[f.g.id] })}
									>
										<span class="name">{f.label}</span>
										<span class="fp-cnt mono">{f.workloads.length}</span>
									</button>
								</div>
							</td>
							{#each f.cells as x, k (k)}
								<td class="p0" style:background={x.bg}>
									<div class="wcell mono" style:color={x.color} data-tip-card={x.tip}>
										{x.text}{#if x.lazy && x.avg != null}<span class="lazy-tag">lazy</span>{/if}
									</div>
								</td>
							{/each}
						</tr>
						{#if expanded[f.g.id]}
							{#each f.workloadRows as wr (wr.wl.id)}
								<tr class="subrow">
									<td class="stick item sub-item">
										<span class="wname" title={wr.wl.description}>{wr.wl.name}</span>
										<span class="kind-tag">{wr.wl.kind === 'instruction-stress' ? 'stress' : 'kernel'}</span>
									</td>
									{#each wr.cells as x, k (k)}
										<td class="p0" style:background={x.bg}>
											<div class="wcell mono sub-val" style:color={x.color} data-tip-card={x.tip}>
												{x.text}
											</div>
										</td>
									{/each}
								</tr>
							{/each}
						{/if}
					{/each}
				{/if}
			{:else}
				<tr>
					<td colspan={Math.max(cols.length + 1, 2)} class="empty small fg3">
						No feature-performance workloads match the current filters.
					</td>
				</tr>
			{/each}
		</MatrixTable>
	</section>
{/if}

<style>
	.fp-section {
		margin-top: 28px;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}
	.fp-head {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: 8px;
	}
	.fp-head h2 {
		margin: 0;
		font-size: 16px;
		font-weight: 600;
	}
	.fp-controls {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 8px;
	}
	.fp-btn {
		margin-left: auto;
		padding: 3px 9px;
		font-size: 12px;
		color: var(--fg2);
		border: 1px solid var(--line2);
		background: transparent;
		cursor: pointer;
	}
	.fp-btn:hover {
		color: var(--fg);
		background: var(--bg3);
	}
	.phase-note {
		font-size: 12px;
		color: var(--fg2);
		border-left: 2px solid var(--line2);
		padding-left: 10px;
	}
	.item {
		padding: 5px 12px;
	}
	.item-line {
		display: grid;
		grid-template-columns: 14px minmax(0, 1fr);
		column-gap: 6px;
		align-items: center;
	}
	.corpus-toggle {
		font-size: 12px;
		width: 14px;
		flex-shrink: 0;
		color: var(--fg2);
		cursor: pointer;
	}
	.name-btn {
		display: flex;
		align-items: center;
		gap: 6px;
		width: 100%;
		min-width: 0;
		text-align: left;
		cursor: pointer;
	}
	.name {
		font-size: 12.5px;
		color: var(--fg);
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.fp-cnt {
		margin-left: auto;
		font-size: 10.5px;
		color: var(--fg3);
		flex-shrink: 0;
	}
	.wcell {
		display: flex;
		align-items: center;
		justify-content: flex-end;
		padding: 5px 10px;
		min-height: 30px;
		width: 100%;
		box-sizing: border-box;
		font-size: 11.5px;
		white-space: nowrap;
	}
	.sub-item {
		padding: 4px 12px 4px 28px;
		display: flex;
		align-items: center;
		gap: 6px;
	}
	.wname {
		font-size: 11.5px;
		color: var(--fg2);
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.kind-tag,
	.lazy-tag {
		font-size: 9px;
		line-height: 1.4;
		letter-spacing: 0.03em;
		text-transform: uppercase;
		padding: 0 4px;
		border: 1px solid var(--line2);
		border-radius: 3px;
		color: var(--fg3);
		flex-shrink: 0;
	}
	.kind-tag {
		margin-left: auto;
	}
	.lazy-tag {
		margin-left: 5px;
	}
	.sub-val {
		font-size: 11px;
		min-height: 26px;
	}
	.empty {
		padding: 18px 12px;
		text-align: center;
	}
</style>
