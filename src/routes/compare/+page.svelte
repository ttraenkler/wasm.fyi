<script lang="ts">
	import { markerDash } from '$lib/data/engine-marker';
	import PageHead from '$lib/components/PageHead.svelte';
	import HeadToHead from '$lib/components/HeadToHead.svelte';
	import RtLabel from '$lib/components/RtLabel.svelte';
	import Seg from '$lib/components/Seg.svelte';
	import { CFG, execOf } from '$lib/data/runtimes';
	import type { Cfg, CfgId } from '$lib/data/types';
	import { fmtU, n0, pc } from '$lib/format';
	import { absOf, isOff, isVisible } from '$lib/model';
	import { ui } from '$lib/state.svelte';

	// Phase vector per config: [compile, instantiate, first call, steady per call, cached load, tier-up calls?, pre-tier per call?]
	type Phases = (number | null)[];

	const W = 520;
	const HC = 340;
	const pl = 50;
	const pr = 10;
	const pt = 14;
	const pb = 28;
	const MAX_BARS = 16;

	let showAllBars = $state(false);
	const hovered = $derived(ui.hoveredEngine);
	const setHover = (id: CfgId | null) => {
		ui.hoveredEngine = id;
	};

	const n = $derived(Math.max(1, Math.round(Math.pow(10, ui.xLog))));
	const stead = (a: Phases, k: number) => {
		const [, , , per, , tier, pre] = a as number[];
		return tier ? Math.min(k, tier) * pre + Math.max(0, k - tier) * per : k * per;
	};
	const total = (a: Phases, k: number): number | null => {
		const [comp, inst, first, , cached] = a as number[];
		if (ui.xReuse === 'single') return comp + inst + first + stead(a, k - 1);
		if (ui.xReuse === 'cached') return a[4] == null ? null : cached + inst + first + stead(a, k - 1);
		return comp + k * (inst + first);
	};

	const model = $derived.by(() => {
		const s = ui.scope;
		const W0 = Object.fromEntries(
			CFG.map((c) => {
				const comp = absOf(s, 'lat', c.id, 0)?.v ?? (execOf(c) === 'interpreter' ? 0 : null);
				const inst = absOf(s, 'lat', c.id, 1)?.v ?? null;
				const first = absOf(s, 'lat', c.id, 2)?.v ?? null;
				const steady = absOf(s, 'lat', c.id, 3)?.v ?? null;
				const ok =
					comp != null &&
					inst != null &&
					first != null &&
					steady != null &&
					Number.isFinite(comp) &&
					Number.isFinite(inst) &&
					Number.isFinite(first) &&
					Number.isFinite(steady) &&
					inst > 0 &&
					first > 0 &&
					steady > 0;
				return [c.id, ok ? [comp, inst, first, steady, null] : null];
			})
		);
		const excluded: { c: Cfg; why: string }[] = [];
		const live: { c: Cfg; a: Phases }[] = [];
		for (const c of CFG) {
			if (!isVisible(s, c)) continue;
			const a = W0[c.id];
			if (isOff(s, c.id)) excluded.push({ c, why: 'unavailable on this machine' });
			else if (!a) excluded.push({ c, why: 'missing aggregate phase measurement in the selected scope' });
			else if (total(a, 1) == null) excluded.push({ c, why: 'cached-artifact loading was not measured' });
			else live.push({ c, a });
		}
		const now = live.map((x) => ({ ...x, t: total(x.a, n)! })).sort((a, b) => a.t - b.t);
		const tmin = now[0]?.t || 1;
		const tmax = now.at(-1)?.t || 1;
		const bars = now.map((x, i) => ({
			c: x.c,
			rank: i + 1,
			w: (8 + 92 * (Math.log(x.t / tmin) / (Math.log(tmax / tmin) || 1))).toFixed(1) + '%',
			text: fmtU(x.t, 'ms')
		}));
		const grid = Array.from({ length: 61 }, (_, i) => Math.max(1, Math.round(Math.pow(10, i / 10))));
		const allT = live.flatMap((x) => [total(x.a, 1)!, total(x.a, 1e6)!]);
		const lo = Math.log10(Math.min(...(allT.length?allT:[1])));
		const hi = Math.log10(Math.max(...(allT.length?allT:[10])));
		const X = (k: number) => pl + (Math.log10(k) / 6) * (W - pl - pr);
		const Y = (t: number) => pt + (1 - (Math.log10(t) - lo) / (hi - lo || 1)) * (HC - pt - pb);
		const lines = live.map((x) => ({
			c: x.c,
			t: total(x.a, n)!,
			p: grid.map((k) => X(k).toFixed(1) + ',' + Y(total(x.a, k)!).toFixed(1)).join(' ')
		}));
		const yTicks = [];
		for (let e = Math.ceil(lo); e <= hi; e++) yTicks.push({ y: Y(10 ** e).toFixed(1), t: pc(Y(10 ** e), HC), label: fmtU(10 ** e, 'ms') });
		const xTicks = [0, 1, 2, 3, 4, 5, 6].map((e) => ({ l: pc(X(10 ** e), W), label: e === 0 ? '1' : '10' + '⁰¹²³⁴⁵⁶'[e] }));
		const cross: { n: string; c: Cfg }[] = [];
		let prev: Cfg | null = null;
		for (let k = 0; live.length && k <= 600; k++) {
			const nn = Math.max(1, Math.round(Math.pow(10, k / 100)));
			const L = live.map((x) => ({ c: x.c, t: total(x.a, nn)! })).sort((a, b) => a.t - b.t)[0];
			if (!prev || L.c.id !== prev.id) {
				cross.push({ n: nn === 1 ? 'from 1 call' : '≈ ' + n0(nn) + ' calls', c: L.c });
				prev = L.c;
			}
		}
		return { bars, lines, yTicks, xTicks, curX: X(n).toFixed(1), cross, excluded };
	});

	const visibleBars = $derived(showAllBars ? model.bars : model.bars.slice(0, MAX_BARS));
	const orderedLines = $derived(
		hovered ? [...model.lines.filter((l) => l.c.id !== hovered), ...model.lines.filter((l) => l.c.id === hovered)] : model.lines
	);

	const formula = $derived(
		ui.xReuse === 'single'
			? 'total = compile + instantiate + first call + Σ per-call time (calls 2…n)'
			: ui.xReuse === 'shared'
				? 'total = compile + n × (instantiate + first call)'
				: 'total = load cached artifact + instantiate + first call + Σ per-call time (calls 2…n)'
	);
</script>

<svelte:head>
	<title>Compare · wasm.fyi</title>
</svelte:head>

<PageHead title="Compare">
	{#snippet sub()}
		Head-to-head runtime comparison and startup-vs-throughput scaling model.
	{/snippet}
</PageHead>

<HeadToHead />

<div class="sec-head">
	<h2>Startup vs. throughput scaling</h2>
</div>
<div class="row">
	<Seg
		options={[
			['single', 'One instance, many calls'],
			['shared', 'Fresh instance per call · shared module'],
			['cached', 'Cached compiled artifact']
		]}
		value={ui.xReuse}
		onselect={(v) => (ui.xReuse = v as typeof ui.xReuse)}
		label="Reuse"
	/>
</div>
<div class="panel ctl">
	<label class="slider">
		<span class="kicker nowrap">Invocations</span>
		<input type="range" min="0" max="6" step="0.05" bind:value={ui.xLog} aria-label="Number of invocations (log scale)" />
		<span class="mono nval">{n0(n)}</span>
	</label>
	<code class="mono formula">{formula}</code>
</div>
<div class="cards scale-cards">
	<div class="card bar-card">
		<div><div class="card-title">Estimated total at {n0(n)} calls</div><div class="note">ranked · bar length on log scale</div></div>
		<div class="bars-list">
			{#each visibleBars as b (b.c.id)}
				<div
					class="brow"
					class:hi={hovered === b.c.id}
					class:dim={hovered != null && hovered !== b.c.id}
					role="presentation"
					onpointerenter={() => setHover(b.c.id)}
					onpointerleave={() => { if (hovered === b.c.id) setHover(null); }}
				>
					<span class="mono small fg3">{b.rank}</span>
					<RtLabel c={b.c} />
					<span class="bar" style:width={b.w} style:background={b.c.col}></span>
					<span class="mono r">{b.text}</span>
				</div>
			{/each}
		</div>
		{#if model.bars.length > MAX_BARS}
			<button class="expand-btn mono" onclick={() => (showAllBars = !showAllBars)}>
				{showAllBars ? `Show top ${MAX_BARS} ▴` : `Show all ${model.bars.length} runtimes ▾`}
			</button>
		{/if}
	</div>
	<div class="card g6 chart-card">
		<div><div class="card-title">Total vs invocations</div><div class="note">log–log · vertical line = current setting · hover any line or runtime</div></div>
		<div class="chart">
			<svg viewBox="0 0 {W} {HC}">
				{#each model.yTicks as t (t.y)}<line x1="50" x2="510" y1={t.y} y2={t.y} style="stroke:var(--line)" />{/each}
				<line x1={model.curX} x2={model.curX} y1={pt} y2={HC - pb} style="stroke:var(--fg2);stroke-dasharray:3 3" />
				{#each orderedLines as l (l.c.id)}
					<polyline
						points={l.p}
						style:stroke={l.c.col}
						style:stroke-dasharray={markerDash(l.c)}
						class="ln"
						class:hi={hovered === l.c.id}
						class:dim={hovered != null && hovered !== l.c.id}
					/>
					<polyline
						points={l.p}
						class="ln-hit"
						role="presentation"
						data-tip="{l.c.rt} {l.c.be} · {fmtU(l.t, 'ms')} at {n0(n)} calls"
						onpointerenter={() => setHover(l.c.id)}
						onpointerleave={() => { if (hovered === l.c.id) setHover(null); }}
					/>
				{/each}
			</svg>
			{#each model.yTicks as t (t.y)}<span class="axis-label" style:left="8.5%" style:top={t.t} style:transform="translate(-100%,-50%)">{t.label}</span>{/each}
			{#each model.xTicks as t (t.l)}<span class="axis-label" style:left={t.l} style:top="94%" style:transform="translateX(-50%)">{t.label}</span>{/each}
		</div>
	</div>
</div>
<div class="cards narrow">
	<div class="list">
		<div class="kicker">Where the lowest-total choice changes</div>
		{#each model.cross as c, i (i)}
			<div class="li"><span class="mono fg2 n">{c.n}</span><RtLabel c={c.c} /></div>
		{/each}
	</div>
	<div class="list">
		<div class="kicker">Excluded from this model</div>
		{#each model.excluded as c (c.c.id)}
			<div class="li"><RtLabel c={c.c} /><span class="fg2 why">{c.why}</span></div>
		{/each}
		<div class="note mt4">
			This model sums independently measured phase medians from the same sealed report. Steady cost is assumed constant; tier-up curves and cached-artifact load costs were not collected. The estimate is not a measured percentile.
		</div>
	</div>
</div>

<style>
	.scale-cards {
		align-items: stretch;
	}
	.bar-card,
	.chart-card {
		display: flex;
		flex-direction: column;
		height: 100%;
		box-sizing: border-box;
	}
	.bars-list {
		flex: 1;
		display: flex;
		flex-direction: column;
		gap: 3px;
	}
	.expand-btn {
		margin-top: 8px;
		padding: 5px 10px;
		font-size: 11px;
		color: var(--fg2);
		background: var(--bg);
		border: 1px solid var(--line);
		text-align: center;
		cursor: pointer;
	}
	.expand-btn:hover {
		color: var(--fg);
		border-color: var(--fg3);
	}
	.sec-head {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 6px 12px;
		border-top: 1px solid var(--line);
		padding-top: 16px;
		margin-top: 6px;
	}
	.sec-head h2 {
		font-size: 14px;
		font-weight: 600;
	}
	.ctl {
		display: flex;
		flex-wrap: wrap;
		gap: 8px 16px;
		align-items: center;
		padding: 10px 14px;
	}
	.slider {
		display: flex;
		align-items: center;
		gap: 10px;
		flex: 1 1 320px;
	}
	input[type='range'] {
		flex: 1;
		accent-color: var(--fg2);
	}
	.nval {
		font-size: 16px;
		min-width: 90px;
		text-align: right;
	}
	.formula {
		font-size: 11px;
		color: var(--fg2);
		flex: 1 1 360px;
	}
	.brow {
		display: grid;
		grid-template-columns: 18px minmax(0, 170px) 1fr 80px;
		gap: 8px;
		align-items: center;
		font-size: 12px;
		padding: 2px 4px;
		margin: 0 -4px;
		transition: opacity 0.12s ease, background-color 0.12s ease;
	}
	.brow.hi {
		background: var(--hover);
	}
	.brow.hi .bar {
		opacity: 1;
	}
	.brow.dim {
		opacity: 0.3;
	}
	/* long backend names are cut short instead of running into the bars */
	.brow > :global(.label) {
		min-width: 0;
		overflow: hidden;
	}
	.brow :global(.rl) {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.bar {
		height: 8px;
		opacity: 0.85;
	}
	.g6 {
		gap: 6px;
	}
	.chart {
		position: relative;
		flex: 1;
		display: flex;
		flex-direction: column;
		justify-content: center;
	}
	svg {
		width: 100%;
		height: auto;
		display: block;
	}
	.ln {
		fill: none;
		stroke-width: 1.6;
		transition: opacity 0.12s ease, stroke-width 0.12s ease;
		pointer-events: none;
	}
	.ln.hi {
		stroke-width: 3;
		opacity: 1;
	}
	.ln.dim {
		opacity: 0.14;
	}
	.ln-hit {
		fill: none;
		stroke: transparent;
		stroke-width: 11;
		cursor: pointer;
	}
	.narrow {
		grid-template-columns: repeat(auto-fit, minmax(min(320px, 100%), 1fr));
	}
	.list {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.li {
		display: flex;
		gap: 10px;
		align-items: center;
		font-size: 12px;
		border-bottom: 1px solid var(--line);
		padding: 4px 0;
	}
	.n {
		min-width: 130px;
	}
	.why {
		margin-left: auto;
		text-align: right;
	}
	.mt4 {
		margin-top: 4px;
	}
</style>
