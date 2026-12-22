<script lang="ts">
	import { onMount } from 'svelte';
	import { FEATURE_ROWS } from '$lib/data/features';
	import { fmtU } from '$lib/format';
	import { heatFields } from '$lib/heat';
	import { ui } from '$lib/state.svelte';
	import { tipCard } from '$lib/tip';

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

	const MACHINE_TO_PLATFORM: Record<string, string> = {
		m1: 'darwin-arm64',
		m2: 'linux-amd64-5950x',
		m3: 'linux-amd64-5950x'
	};
	const FEATURE_LABELS = new Map(FEATURE_ROWS.map((f) => [f.id, f.name]));

	let payload = $state<FeaturePerfPayload | null>(null);
	let loading = $state(true);
	let expanded = $state<Record<string, boolean>>({});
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
			// Live API unavailable during static-only preview; keep empty gracefully.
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

	const activeEngines = $derived.by(() => {
		if (!payload) return [];
		return [...payload.engines]
			.filter((e) => e.passed > 0)
			.sort((a, b) => b.passed - a.passed || a.id.localeCompare(b.id));
	});

	const featureGroups = $derived(payload?.features ?? []);
	const totalWorkloads = $derived(featureGroups.reduce((s, g) => s + g.workloads.length, 0));

	function rowHeat(vals: (number | null)[]) {
		return heatFields(vals);
	}

	function toggle(fid: string) {
		expanded = { ...expanded, [fid]: !expanded[fid] };
	}
</script>

{#if !loading && activeEngines.length > 0 && featureGroups.length > 0}
	<section class="fp-section" aria-labelledby="fp-heading">
		<div class="fp-head">
			<div>
				<h2 id="fp-heading">Feature Performance</h2>
				<p class="fp-sub">
					{totalWorkloads} original source-built workloads across {featureGroups.length} post-MVP features
					({payload?.machine}). Cells show per-feature geometric mean steady execution when every workload in the feature passes; click any feature row to inspect individual kernels.
				</p>
			</div>
		</div>

		<div class="tbl-wrap">
			<table class="mx fp-tbl">
				<thead>
					<tr>
						<th class="stick th-label">Feature</th>
						{#each activeEngines as eng (eng.id)}
							<th class="colh fp-eng">
								<span class="fp-rt">{eng.engine}</span>
								<span class="fp-be">{eng.backend}</span>
								<span class="fp-cov mono">{eng.passed}/{eng.total}</span>
							</th>
						{/each}
					</tr>
				</thead>
				<tbody>
					{#each featureGroups as g (g.id)}
						{@const vals = activeEngines.map((e) => e.features[g.id]?.steady_ms ?? null)}
						{@const colors = rowHeat(vals)}
						<tr class="fp-row">
							<td class="stick fp-feat">
								<button class="fp-toggle" onclick={() => toggle(g.id)} aria-expanded={!!expanded[g.id]}>
									<span class="fp-chev">{expanded[g.id] ? '▾' : '▸'}</span>
									<span class="fp-fname">{FEATURE_LABELS.get(g.id) ?? g.name}</span>
									<span class="fp-meta mono">{g.workloads.length}</span>
								</button>
							</td>
							{#each activeEngines as eng, ei (eng.id)}
								{@const cell = eng.features[g.id]}
								{@const ms = cell?.steady_ms ?? null}
								{@const bg = ms != null ? colors[ei] : 'transparent'}
								<td
									class="fp-cell mono"
									style:background={bg}
									data-tip-card={tipCard({
										kicker: `${FEATURE_LABELS.get(g.id) ?? g.id} · ${g.spec}`,
										title: `${eng.engine} ${eng.backend}`,
										value: ms != null ? `~${fmtU(ms, 'ms')}` : cell && cell.passed > 0 ? `${cell.passed}/${cell.total} passed` : 'unsupported',
										note: ms != null ? `Geometric mean steady latency across all ${cell.total} workloads.` : cell ? `${cell.passed} of ${cell.total} workloads passed.` : ''
									})}
								>
									{#if ms != null}
										~{fmtU(ms, 'ms')}
									{:else if cell && cell.passed > 0}
										<span class="fp-part">{cell.passed}/{cell.total}</span>
									{:else}
										<span class="fp-na">—</span>
									{/if}
								</td>
							{/each}
						</tr>
						{#if expanded[g.id]}
							{#each g.workloads as wl (wl.id)}
								{@const wvals = activeEngines.map((e) => {
									const wc = e.features[g.id]?.workloads[wl.id];
									return wc?.status === 'ok' && wc.steady_ms != null ? wc.steady_ms : null;
								})}
								{@const wcolors = rowHeat(wvals)}
								<tr class="fp-subrow">
									<td class="stick fp-wl">
										<span class="fp-wname">{wl.name}</span>
										<span class="fp-kind">{wl.kind === 'instruction-stress' ? 'stress' : 'kernel'}</span>
									</td>
									{#each activeEngines as eng, ei (eng.id)}
										{@const wc = eng.features[g.id]?.workloads[wl.id]}
										{@const wms = wc?.status === 'ok' ? wc.steady_ms ?? null : null}
										<td
											class="fp-cell mono"
											style:background={wms != null ? wcolors[ei] : 'transparent'}
											data-tip-card={tipCard({
												kicker: wl.id,
												title: `${eng.engine} ${eng.backend}`,
												value: wms != null ? fmtU(wms, 'ms') : wc?.status || 'unsupported',
												note: wl.description || ''
											})}
										>
											{#if wms != null}
												{fmtU(wms, 'ms')}
											{:else}
												<span class="fp-na">—</span>
											{/if}
										</td>
									{/each}
								</tr>
							{/each}
						{/if}
					{/each}
				</tbody>
			</table>
		</div>
	</section>
{/if}

<style>
	.fp-section {
		margin-top: 28px;
		display: flex;
		flex-direction: column;
		gap: 12px;
	}
	.fp-head h2 {
		margin: 0 0 4px;
		font-size: 16px;
		font-weight: 600;
	}
	.fp-sub {
		margin: 0;
		font-size: 12.5px;
		color: var(--fg2);
		max-width: 78ch;
	}
	.fp-tbl {
		min-width: 720px;
	}
	.fp-eng {
		text-align: center;
		padding: 6px 8px;
		line-height: 1.25;
	}
	.fp-rt {
		display: block;
		font-weight: 600;
		font-size: 11.5px;
		color: var(--fg);
	}
	.fp-be {
		display: block;
		font-size: 10.5px;
		color: var(--fg2);
	}
	.fp-cov {
		display: block;
		font-size: 10px;
		color: var(--fg3);
		margin-top: 2px;
	}
	.fp-feat {
		padding: 0;
	}
	.fp-toggle {
		display: flex;
		align-items: center;
		gap: 6px;
		width: 100%;
		padding: 6px 10px;
		background: transparent;
		border: 0;
		color: var(--fg);
		font: inherit;
		font-size: 12.5px;
		text-align: left;
		cursor: pointer;
	}
	.fp-toggle:hover {
		background: var(--bg3);
	}
	.fp-chev {
		color: var(--fg3);
		width: 10px;
		flex-shrink: 0;
	}
	.fp-fname {
		font-weight: 500;
	}
	.fp-meta {
		margin-left: auto;
		font-size: 10.5px;
		color: var(--fg3);
	}
	.fp-cell {
		text-align: right;
		padding: 5px 8px;
		font-size: 11.5px;
		white-space: nowrap;
	}
	.fp-part {
		color: var(--fg2);
		font-size: 11px;
	}
	.fp-na {
		color: var(--fg3);
	}
	.fp-subrow .fp-wl {
		padding: 4px 10px 4px 26px;
		font-size: 11.5px;
		color: var(--fg2);
		display: flex;
		align-items: center;
		gap: 6px;
	}
	.fp-wname {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.fp-kind {
		margin-left: auto;
		font-size: 9.5px;
		text-transform: uppercase;
		letter-spacing: 0.03em;
		padding: 0 4px;
		border: 1px solid var(--line2);
		border-radius: 3px;
		color: var(--fg3);
		flex-shrink: 0;
	}
</style>
