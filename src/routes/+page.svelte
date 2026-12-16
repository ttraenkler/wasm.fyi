<script lang="ts">
	import Brand from '$lib/components/Brand.svelte';
	import Swatch from '$lib/components/Swatch.svelte';
	import { allAdapters, declaredFeature } from '$lib/data/adapters';
	import { FEATS, PROPS } from '$lib/data/features';
	import { RTS } from '$lib/data/runtimes';
	import { UNIT } from '$lib/data/snapshot';
	import { fmtU, n0 } from '$lib/format';
	import { PROPOSAL_IDS, href, siteHref } from '$lib/links';
	import { ui } from '$lib/state.svelte';
	import { supportOf } from '$lib/support';
	import { inspectWasmBinary, type WasmInspection } from '$lib/wasm-inspect';
	import { HOME_METRICS as METRICS, type HomeMetric as MetricId } from '$lib/homepage';
	import featureCatalog from '../../engines/features-catalog.json';

	const IDS = Object.keys(METRICS) as MetricId[];
	const TOP = 8;
	let sortBy = $state<MetricId>('steady');

	function tabKey(e: KeyboardEvent) {
		const i = IDS.indexOf(sortBy);
		const next =
			e.key === 'ArrowRight'
				? (i + 1) % IDS.length
				: e.key === 'ArrowLeft'
					? (i - 1 + IDS.length) % IDS.length
					: e.key === 'Home'
						? 0
						: e.key === 'End'
							? IDS.length - 1
							: -1;
		if (next < 0) return;
		e.preventDefault();
		sortBy = IDS[next];
		(e.currentTarget as HTMLElement).querySelectorAll<HTMLButtonElement>('[role=tab]')[next]?.focus();
	}

	let { data } = $props();
	const machine = $derived(data.home?.machines[ui.machine]);
	const ranked = $derived(machine?.metrics[sortBy].rows ?? []);
	const rankedCount = $derived(machine?.metrics[sortBy].total ?? 0);
	const benchHref = $derived(
		siteHref(
			sortBy === 'calls'
				? href('/benchmarks', { view: 'calls' })
				: href('/benchmarks', { metric: sortBy === 'e2e' ? 'steady' : sortBy })
		)
	);

	const logBar = (values: number[]) => {
		const lo = values.length ? Math.max(Math.min(...values), 1e-6) : 1;
		const span = 1 + Math.log2(Math.max(...values, lo) / lo);
		return (v: number) => ((1 + Math.log2(Math.max(v, lo) / lo)) / span) * 100;
	};
	const barOf = $derived(logBar(ranked.slice(0, TOP).map((r) => r.v)));
	const fmt = (v: number) => fmtU(v, UNIT[METRICS[sortBy].group]);
	const updated = $derived(machine?.updated);
	const host = $derived(machine?.host ?? '');
	const samples = $derived(data.home?.samples ?? { all: 0, latest: 0 });
	const feat = $derived(machine?.features);
	const runtimeCount = allAdapters().length;

	// Proposal adoption bars (SIMD, WasmGC, Memory64, Threads)
	const proposalBars = $derived(
		PROPOSAL_IDS.map((id) => {
			const pf = FEATS.find((f) => f.id === id);
			let y = 0;
			let f = 0;
			let p = 0;
			const total = RTS.length;
			if (pf) {
				for (const r of RTS) {
					const c = supportOf(r.id, pf, ui.scope);
					if (c === 'y') y++;
					else if (c === 'f') f++;
					else if (c === 'p') p++;
				}
			}
			return { id, title: PROPS[id].title, y, f, p, total };
		})
	);

	// Client-side .wasm binary dropzone
	const FEAT_NAME: Record<string, string> = (() => {
		const map: Record<string, string> = {};
		const groups = (featureCatalog as { groups?: Array<{ features?: Array<{ id: string; name: string }> }> }).groups ?? [];
		for (const g of groups) {
			for (const f of g.features ?? []) map[f.id] = f.name;
		}
		return map;
	})();

	let wasmCheck = $state<WasmInspection | null>(null);
	let dragDepth = $state(0);
	const dragging = $derived(dragDepth > 0);
	let fileInput = $state<HTMLInputElement>();

	async function handleFile(file: File | undefined | null) {
		if (!file) return;
		const buf = new Uint8Array(await file.arrayBuffer());
		wasmCheck = inspectWasmBinary(buf, file.name);
	}

	function onWinDragEnter(e: DragEvent) {
		if (e.dataTransfer?.types?.includes('Files')) {
			e.preventDefault();
			dragDepth++;
		}
	}
	function onWinDragOver(e: DragEvent) {
		if (e.dataTransfer?.types?.includes('Files')) e.preventDefault();
	}
	function onWinDragLeave() {
		dragDepth = Math.max(0, dragDepth - 1);
	}
	function onWinDrop(e: DragEvent) {
		if (!e.dataTransfer?.files?.length) return;
		e.preventDefault();
		dragDepth = 0;
		void handleFile(e.dataTransfer.files[0]);
	}

	const wasmCompat = $derived.by(() => {
		if (!wasmCheck || wasmCheck.error) return null;
		const adapters = allAdapters();
		const ok: typeof adapters = [];
		const flag: { a: (typeof adapters)[number]; flags: string[] }[] = [];
		const miss: typeof adapters = [];
		for (const a of adapters) {
			const missing: string[] = [];
			const flags: string[] = [];
			for (const fid of wasmCheck.features) {
				const d = declaredFeature(a.id, fid);
				const f = FEATS.find((x) => x.id === fid);
				const code = f ? supportOf(a.id, f, ui.scope) : undefined;
				const supported =
					d?.status === 'default' || d?.status === 'flag' || d?.status === 'plugin' || code === 'y' || code === 'f';
				if (!supported) missing.push(fid);
				else if (d?.status === 'flag') flags.push(d.flag || fid);
				else if (d?.status === 'plugin') flags.push(d.plugin || fid);
			}
			if (missing.length) miss.push(a);
			else if (flags.length) flag.push({ a, flags });
			else ok.push(a);
		}
		return { ok, flag, miss, total: adapters.length };
	});
</script>

<svelte:window ondragenter={onWinDragEnter} ondragover={onWinDragOver} ondragleave={onWinDragLeave} ondrop={onWinDrop} />

<svelte:head>
	<title>wasm.fyi — The reference for WebAssembly runtimes</title>
</svelte:head>

{#if dragging}
	<div class="drop-overlay" aria-hidden="true">
		<div class="drop-overlay-box mono">
			<span class="drop-ico">↓ .wasm</span>
			<span>Drop your <strong>.wasm</strong> binary anywhere to inspect runtime compatibility</span>
		</div>
	</div>
{/if}

<div class="home">
	<header class="hero">
		<div class="mark">
			<h1><Brand width={400} /></h1>
			<p class="tag">Open, bare-metal WebAssembly runtime benchmarks &amp; spec conformance.</p>
		</div>
		{#if samples.all}
			<div class="captures">
				<span class="big mono">{n0(samples.all)}</span>
				<span class="cap">timing samples captured</span>
				{#if samples.latest}<span class="cap sub mono">{n0(samples.latest)} in current snapshot</span>{/if}
			</div>
		{/if}
	</header>

	<!-- Infographic KPI strip -->
	<div class="kpis" aria-label="Dataset overview">
		<a class="kpi" href={siteHref('/runtimes')}>
			<span class="kval mono">{runtimeCount}</span>
			<span class="klab">Runtimes</span>
			<span class="ksub">JIT · AOT · Interpreter →</span>
		</a>
		<a class="kpi" href={siteHref('/benchmarks')}>
			<span class="kval mono">{machine?.workloads ?? 300}</span>
			<span class="klab">Workloads</span>
			<span class="ksub">Public + blind holdout →</span>
		</a>
		<a class="kpi" href={siteHref('/features')}>
			<span class="kval mono">{feat?.support.families ?? 20}</span>
			<span class="klab">Spec families</span>
			<span class="ksub">100 conformance tests →</span>
		</a>
		<a class="kpi" href={siteHref('/compare')}>
			<span class="kval mono">A vs B</span>
			<span class="klab">Compare</span>
			<span class="ksub">Head-to-head &amp; scaling →</span>
		</a>
	</div>

	<!-- Drop a .wasm file bar -->
	<section class="dropzone" class:drag={dragging} aria-label="Check WebAssembly binary compatibility">
		<input
			bind:this={fileInput}
			type="file"
			accept=".wasm,application/wasm"
			class="sr-only"
			onchange={(e) => {
				const f = (e.currentTarget as HTMLInputElement).files?.[0];
				void handleFile(f);
				(e.currentTarget as HTMLInputElement).value = '';
			}}
		/>
		{#if !wasmCheck}
			<button class="drop-btn" onclick={() => fileInput?.click()}>
				<span class="drop-ico mono">↓ .wasm</span>
				<span class="drop-copy">
					<strong>Drop a .wasm binary here</strong> to see which runtimes can run it
				</span>
				<span class="drop-meta mono">parsed locally · never uploaded</span>
			</button>
		{:else if wasmCheck.error}
			<div class="drop-res">
				<span class="mono small err">{wasmCheck.error}</span>
				<button class="dclear mono" onclick={() => (wasmCheck = null)}>Clear</button>
			</div>
		{:else if wasmCompat}
			<div class="drop-res">
				<div class="dr-top">
					<span class="mono small fg"><strong>{wasmCheck.fileName}</strong></span>
					<span class="mono micro fg3">{(wasmCheck.bytes / 1024).toFixed(1)} KiB · {wasmCheck.isComponent ? 'Component' : 'Core Wasm'}</span>
					<span class="mono micro fg2">
						· {wasmCompat.ok.length} out of the box{#if wasmCompat.flag.length} · {wasmCompat.flag.length} behind flag{/if}
					</span>
					<div class="dr-acts">
						<a class="dlink mono" href={siteHref('/runtimes')}>Open Finder →</a>
						<button class="dclear mono" onclick={() => (wasmCheck = null)}>Clear</button>
					</div>
				</div>
				<div class="dr-chips">
					{#if wasmCheck.features.length}
						{#each wasmCheck.features as fid (fid)}
							<span class="chip mono">{FEAT_NAME[fid] || fid}</span>
						{/each}
					{:else}
						<span class="chip mono">Pure Wasm 1.0 (MVP)</span>
					{/if}
				</div>
				<div class="dr-rts">
					{#each wasmCompat.ok as a (a.id)}
						<a class="rt-pill ok mono" href={siteHref(`/runtimes/${a.id}`)}>✓ {a.name}</a>
					{/each}
					{#each wasmCompat.flag as item (item.a.id)}
						<a class="rt-pill flag mono" href={siteHref(`/runtimes/${item.a.id}`)} data-tip="Needs: {item.flags.join(', ')}">⚑ {item.a.name}</a>
					{/each}
				</div>
			</div>
		{/if}
	</section>

	<!-- Two-column visual infographic grid -->
	<div class="duo">
		<section aria-labelledby="lb-title">
			<div class="lb-head">
				<h2 id="lb-title">Leaderboard</h2>
				<span class="meta">{[host, updated && `updated ${updated}`].filter(Boolean).join(' · ')}</span>
			</div>

			<div class="seg" role="tablist" aria-label="Rank by" tabindex="-1" onkeydown={tabKey}>
				{#each IDS as id (id)}
					<button
						role="tab"
						aria-selected={sortBy === id}
						tabindex={sortBy === id ? 0 : -1}
						aria-controls="lb-list"
						class:on={sortBy === id}
						onclick={() => (sortBy = id)}
					>
						{METRICS[id].label}
					</button>
				{/each}
			</div>

			<div class="box" id="lb-list" role="tabpanel" aria-label="{METRICS[sortBy].label} leaderboard">
				<ol class="lb">
					{#each ranked.slice(0, TOP) as r, i (r.c.id)}
						<li>
							<a href={benchHref}>
								<span class="rank mono">{i + 1}</span>
								<span class="name">
									<Swatch marker={r.c} size={9} />
									<span class="rt">{r.c.rt}</span>
									<span class="be">{r.c.be}</span>
								</span>
								<span class="track"><span class="bar" style:width="{barOf(r.v)}%" style:background={r.c.col}></span></span>
								<span class="val mono">{fmt(r.v)}</span>
							</a>
						</li>
					{:else}
						<li class="empty">Loading…</li>
					{/each}
				</ol>
				<a class="all" href={benchHref}>
					<span>{rankedCount > TOP ? `All ${rankedCount} runtimes` : 'Full benchmarks'}</span>
					<span aria-hidden="true">→</span>
				</a>
			</div>
		</section>

		<div class="side-stack">
			<section aria-labelledby="adopt-title">
				<div class="lb-head">
					<h2 id="adopt-title">Proposal adoption</h2>
					<span class="meta">default · flag · partial</span>
				</div>
				<div class="box pbars">
					{#each proposalBars as p (p.id)}
						<a class="pbar-row" href={siteHref(`/${p.id}`)}>
							<span class="pbar-name">{p.title}</span>
							<span class="pbar-track" aria-hidden="true">
								<span class="pb-y" style:width="{(p.y / p.total) * 100}%"></span>
								<span class="pb-f" style:width="{(p.f / p.total) * 100}%"></span>
								<span class="pb-p" style:width="{(p.p / p.total) * 100}%"></span>
							</span>
							<span class="pbar-val mono">{p.y}/{p.total}</span>
						</a>
					{/each}
				</div>
			</section>

			<section aria-labelledby="prop-title">
				<div class="lb-head">
					<h2 id="prop-title">Spec conformance</h2>
					{#if feat}<span class="meta">{feat.support.families} families</span>{/if}
				</div>
				<div class="box">
					<ol class="lb compact">
						{#each (feat?.support.top ?? []).slice(0, 5) as { who: c, full } (c.id)}
							<li>
								<a href={siteHref(`/runtimes/${c.rt}`)}>
									<span class="rank mono">{feat!.support.top.findIndex((x) => x.full === full) + 1}</span>
									<span class="name"><Swatch marker={c} size={9} /><span class="rt">{c.rt}</span><span class="be">{c.be}</span></span>
									<span class="track"><span class="bar" style:width="{(full / feat!.support.families) * 100}%" style:background={c.col}></span></span>
									<span class="val mono">{full}/{feat!.support.families}</span>
								</a>
							</li>
						{:else}
							<li class="empty">{data.home ? 'Not collected on this host' : 'Loading…'}</li>
						{/each}
					</ol>
					<a class="all" href={siteHref('/features')}><span>Full feature matrix</span><span aria-hidden="true">→</span></a>
				</div>
			</section>
		</div>
	</div>
</div>

<style>
	.home {
		width: 100%;
		max-width: 1120px;
		margin: 0 auto;
		display: flex;
		flex-direction: column;
		gap: 24px;
		padding: 36px 0 24px;
	}

	/* Hero */
	.hero {
		display: flex;
		justify-content: space-between;
		align-items: flex-end;
		gap: 20px 40px;
		flex-wrap: wrap;
		padding-bottom: 24px;
		border-bottom: 1px solid var(--line);
	}
	.mark {
		display: flex;
		flex-direction: column;
		gap: 10px;
	}
	h1 {
		margin: 0;
		line-height: 0;
	}
	.tag {
		margin: 0;
		font-size: 13.5px;
		color: var(--fg3);
	}
	.captures {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		gap: 2px;
		text-align: right;
	}
	.big {
		font-size: clamp(28px, 3.8vw, 44px);
		font-weight: 500;
		line-height: 1;
		letter-spacing: -0.03em;
		color: var(--fg);
	}
	.cap {
		font-size: 12px;
		color: var(--fg3);
	}
	.cap.sub {
		font-size: 11px;
		color: var(--fg3);
		opacity: 0.78;
	}

	/* KPI strip */
	.kpis {
		display: grid;
		grid-template-columns: repeat(4, minmax(0, 1fr));
		border: 1px solid var(--line);
		background: var(--bg2);
	}
	.kpi {
		display: flex;
		flex-direction: column;
		gap: 3px;
		padding: 14px 16px;
		text-decoration: none;
		color: inherit;
		border-right: 1px solid var(--line);
		transition: background-color 0.14s ease;
	}
	.kpi:last-child {
		border-right: 0;
	}
	.kpi:hover {
		background: var(--hover);
	}
	.kval {
		font-size: 24px;
		font-weight: 500;
		letter-spacing: -0.02em;
		color: var(--fg);
		line-height: 1.1;
	}
	.klab {
		font-size: 12.5px;
		font-weight: 500;
		color: var(--fg2);
	}
	.ksub {
		font-size: 11px;
		color: var(--fg3);
	}

	.drop-overlay {
		position: fixed;
		inset: 0;
		z-index: 200;
		background: rgb(0 0 0 / 0.72);
		backdrop-filter: blur(2px);
		display: grid;
		place-items: center;
		padding: 24px;
		pointer-events: none;
	}
	.drop-overlay-box {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 10px;
		padding: 28px 36px;
		border: 1.5px dashed var(--fg2);
		background: var(--bg2);
		color: var(--fg2);
		font-size: 13px;
		text-align: center;
	}
	.drop-overlay-box strong {
		color: var(--fg);
	}
	/* .wasm Dropzone */
	.dropzone {
		border: 1px dashed var(--line2);
		background: var(--bg2);
		transition: border-color 0.14s ease, background-color 0.14s ease;
	}
	.dropzone:hover,
	.dropzone.drag {
		border-color: var(--fg2);
		background: var(--bg3);
	}
	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0, 0, 0, 0);
		border: 0;
	}
	.drop-btn {
		width: 100%;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 14px;
		padding: 12px 16px;
		background: transparent;
		border: 0;
		color: var(--fg2);
		font-size: 12.5px;
		cursor: pointer;
		text-align: left;
	}
	.drop-ico {
		padding: 2px 8px;
		font-size: 11.5px;
		border: 1px solid var(--line2);
		background: var(--bg);
		color: var(--fg);
	}
	.drop-copy strong {
		color: var(--fg);
		font-weight: 500;
	}
	.drop-meta {
		margin-left: auto;
		font-size: 11px;
		color: var(--fg3);
	}
	.drop-res {
		padding: 12px 16px;
		display: flex;
		flex-direction: column;
		gap: 8px;
	}
	.dr-top {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 6px;
	}
	.dr-acts {
		margin-left: auto;
		display: flex;
		align-items: center;
		gap: 8px;
	}
	.dlink {
		font-size: 11px;
		color: var(--fg);
		text-decoration: none;
	}
	.dlink:hover {
		text-decoration: underline;
	}
	.dclear {
		font-size: 11px;
		padding: 2px 8px;
		border: 1px solid var(--line2);
		background: var(--bg);
		color: var(--fg3);
		cursor: pointer;
	}
	.dclear:hover {
		color: var(--fg);
		border-color: var(--fg3);
	}
	.dr-chips,
	.dr-rts {
		display: flex;
		flex-wrap: wrap;
		gap: 5px;
	}
	.chip {
		font-size: 10.5px;
		padding: 1px 6px;
		border: 1px solid var(--line2);
		background: var(--bg);
		color: var(--fg2);
	}
	.rt-pill {
		font-size: 11px;
		padding: 2px 7px;
		text-decoration: none;
		border: 1px solid var(--line);
		color: var(--fg);
	}
	.rt-pill.ok {
		background: oklch(0.76 0.13 160 / 0.16);
		border-color: oklch(0.76 0.13 160 / 0.5);
	}
	.rt-pill.flag {
		background: oklch(0.78 0.14 75 / 0.16);
		border-color: oklch(0.78 0.14 75 / 0.5);
	}
	.err {
		color: var(--st-fail);
	}

	/* Two-column infographic layout */
	.duo {
		display: grid;
		grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr);
		gap: 18px;
		align-items: start;
	}
	.side-stack {
		display: flex;
		flex-direction: column;
		gap: 18px;
	}
	.lb-head {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
		gap: 12px;
		flex-wrap: wrap;
		margin-bottom: 10px;
	}
	h2 {
		margin: 0;
		font-size: 15px;
		font-weight: 600;
		letter-spacing: -0.01em;
	}
	.meta {
		font-size: 11.5px;
		color: var(--fg3);
	}
	.seg {
		display: inline-flex;
		flex-wrap: wrap;
		border: 1px solid var(--line2);
		margin-bottom: 10px;
	}
	.seg button {
		padding: 4px 10px;
		font-size: 11.5px;
		color: var(--fg3);
		border-right: 1px solid var(--line);
	}
	.seg button:last-child {
		border-right: 0;
	}
	.seg button:hover {
		color: var(--fg);
	}
	.seg button.on {
		background: var(--fg);
		color: var(--bg);
		font-weight: 500;
	}
	.box {
		border: 1px solid var(--line);
		background: var(--bg2);
	}
	.lb {
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.lb li + li {
		border-top: 1px solid var(--line);
	}
	.lb li a {
		display: grid;
		grid-template-columns: 20px minmax(110px, 165px) 1fr 74px;
		align-items: center;
		gap: 10px;
		padding: 8px 12px;
		text-decoration: none;
		color: inherit;
		font-size: 12.5px;
	}
	.lb.compact li a {
		grid-template-columns: 18px minmax(100px, 145px) 1fr 48px;
		padding: 7px 12px;
	}
	.lb li a:hover {
		background: var(--hover);
	}
	.rank {
		font-size: 11px;
		color: var(--fg3);
		text-align: right;
	}
	.name {
		display: flex;
		align-items: center;
		gap: 7px;
		min-width: 0;
		white-space: nowrap;
		overflow: hidden;
	}
	.rt {
		color: var(--fg);
		font-weight: 500;
	}
	.be {
		color: var(--fg3);
		font-size: 11.5px;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.track {
		height: 6px;
		background: var(--bg);
		display: block;
		overflow: hidden;
	}
	.bar {
		display: block;
		height: 100%;
		opacity: 0.9;
	}
	.val {
		text-align: right;
		font-size: 12px;
		color: var(--fg);
	}
	.empty {
		padding: 16px 12px;
		font-size: 12.5px;
		color: var(--fg3);
	}
	.all {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 9px 12px;
		border-top: 1px solid var(--line);
		font-size: 12px;
		color: var(--fg2);
		text-decoration: none;
	}
	.all:hover {
		color: var(--fg);
		background: var(--hover);
	}

	/* Proposal adoption bars */
	.pbars {
		display: flex;
		flex-direction: column;
	}
	.pbar-row {
		display: grid;
		grid-template-columns: 78px 1fr 44px;
		align-items: center;
		gap: 10px;
		padding: 9px 12px;
		text-decoration: none;
		color: inherit;
		font-size: 12.5px;
		border-bottom: 1px solid var(--line);
	}
	.pbar-row:last-child {
		border-bottom: 0;
	}
	.pbar-row:hover {
		background: var(--hover);
	}
	.pbar-name {
		font-weight: 500;
		color: var(--fg);
	}
	.pbar-track {
		height: 7px;
		background: var(--bg);
		display: flex;
		overflow: hidden;
	}
	.pb-y {
		background: oklch(0.76 0.13 160 / 0.85);
	}
	.pb-f {
		background: oklch(0.76 0.13 160 / 0.42);
	}
	.pb-p {
		background: var(--fg3);
		opacity: 0.55;
	}
	.pbar-val {
		text-align: right;
		font-size: 11.5px;
		color: var(--fg2);
	}

	@media (max-width: 900px) {
		.kpis {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
		.kpi:nth-child(2) {
			border-right: 0;
		}
		.kpi:nth-child(1),
		.kpi:nth-child(2) {
			border-bottom: 1px solid var(--line);
		}
		.duo {
			grid-template-columns: 1fr;
		}
	}
	@media (max-width: 600px) {
		.home {
			padding: 20px 0 16px;
		}
		.captures {
			align-items: flex-start;
			text-align: left;
		}
		.drop-meta {
			margin-left: 0;
		}
	}
</style>
