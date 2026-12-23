<script lang="ts">
	import { onMount } from 'svelte';
	import GlorpPlatform from '$lib/components/GlorpPlatform.svelte';
	import GlorpScores from '$lib/components/GlorpScores.svelte';
	import { glorpFeed, loadGlorpFeed } from '$lib/api/glorp-feed.svelte';
	import { glorpPlatforms, glorpRunLink } from '$lib/api/glorp-results';
	import { fly } from 'svelte/transition';
	import { cubicOut } from 'svelte/easing';
	import PageHead from '$lib/components/PageHead.svelte';
	import QuadrantChart from '$lib/components/bench/QuadrantChart.svelte';
	import Select from '$lib/components/Select.svelte';
	import Swatch from '$lib/components/Swatch.svelte';
	import { enabledAdapters, declaredFeature, type BindingEcosystem } from '$lib/data/adapters';
	import { FEATS } from '$lib/data/features';
	import { CFG, execOf } from '$lib/data/runtimes';
	import { fmtU } from '$lib/format';
	import { featureSupport } from '$lib/feature-leaders';
	import { heatPassRate } from '$lib/heat';
	import { siteHref } from '$lib/links';
	import { absOf, combinedLatency, isVisible } from '$lib/model';
	import { CALL_PATHS } from '$lib/call-paths';
	import { viewCell } from '$lib/view-data';
	import { ui } from '$lib/state.svelte';
	import { supportOf } from '$lib/support';
	import { inspectWasmBinary, type WasmInspection } from '$lib/wasm-inspect';
	import featureCatalog from '../../../engines/features-catalog.json';

	let selectedGlorpPlatform = $state('');
	const glorpRows = $derived(glorpFeed.snapshot?.results ?? []);
	const glorpPlatformOptions = $derived(glorpPlatforms(glorpRows));
	const glorpPlatform = $derived(glorpPlatformOptions.includes(selectedGlorpPlatform)
		? selectedGlorpPlatform : glorpPlatformOptions[0] ?? '');
	const glorpByTarget = $derived(new Map(glorpRows.filter((row) => row.platform === glorpPlatform)
		.map((row) => [row.target, row])));
	onMount(() => { void loadGlorpFeed(); });

	type WasmSpecFilter = 'any' | '1.0' | '2.0' | '3.0';
	type WasiFilter = 'any' | 'wasi-p1' | 'wasi-p2' | 'wasi-p3';
	type RuntimeTypeFilter = 'any' | 'native' | 'binding' | 'jit' | 'aot' | 'interpreter';
	type HostFilter = 'any' | BindingEcosystem;
	type GuestLangFilter =
		| 'any'
		| 'rust'
		| 'rust-wasip1'
		| 'rust-wasip2'
		| 'c-cpp'
		| 'c-pthreads'
		| 'go-tinygo'
		| 'zig'
		| 'assemblyscript'
		| 'moonbit'
		| 'kotlin-dart'
		| 'ocaml-scheme';
	type WeightKey = 'exec' | 'compile' | 'startup' | 'call' | 'rss' | 'features';

	// Human-readable names for catalog feature IDs (for .wasm inspection chips & missing-feature badges).
	const FEAT_NAME: Record<string, string> = (() => {
		const map: Record<string, string> = {};
		const groups = (featureCatalog as { groups?: Array<{ features?: Array<{ id: string; name: string }> }> }).groups ?? [];
		for (const g of groups) {
			for (const f of g.features ?? []) map[f.id] = f.name;
		}
		return map;
	})();

	// Build Wasm 1.0 / 2.0 / 3.0 required feature sets directly from engines/features-catalog.json.
	const SPEC_IDS: Record<'1.0' | '2.0' | '3.0', string[]> = (() => {
		const out: Record<'1.0' | '2.0' | '3.0', string[]> = { '1.0': [], '2.0': [], '3.0': [] };
		const groups = (featureCatalog as { groups?: Array<{ features?: Array<{ id: string; spec?: string | null }> }> }).groups ?? [];
		for (const g of groups) {
			for (const f of g.features ?? []) {
				if (f.spec === '1.0') {
					out['1.0'].push(f.id);
					out['2.0'].push(f.id);
					out['3.0'].push(f.id);
				} else if (f.spec === '2.0') {
					out['2.0'].push(f.id);
					out['3.0'].push(f.id);
				} else if (f.spec === '3.0') {
					out['3.0'].push(f.id);
				}
			}
		}
		return out;
	})();

	// Symmetric 5-stop priority weights (0..4) so Med (2) sits dead-center at 50%; defaults to Max (4) for all.
	const DEFAULT_WEIGHTS: Record<WeightKey, number> = {
		exec: 4,
		compile: 4,
		startup: 4,
		call: 4,
		rss: 4,
		features: 4
	};
	const WEIGHT_LABELS = ['Off', 'Low', 'Med', 'High', 'Max'] as const;
	let weights = $state<Record<WeightKey, number>>({ ...DEFAULT_WEIGHTS });

	const SLIDERS: { key: WeightKey; label: string; hint: string }[] = [
		{ key: 'exec', label: 'Execution', hint: 'Steady-state speed' },
		{ key: 'compile', label: 'Module load', hint: 'Validation & upfront compile latency' },
		{ key: 'startup', label: 'Startup', hint: 'Module load + instantiate' },
		{ key: 'call', label: 'Call latency', hint: 'Host ↔ Wasm boundary call overhead' },
		{ key: 'rss', label: 'Low memory', hint: 'Peak RSS footprint' },
		{ key: 'features', label: 'Features', hint: 'Spec test coverage' }
	];

	const PRESETS: { id: string; label: string; w: Record<WeightKey, number> }[] = [
		{ id: 'balanced', label: 'All max', w: { ...DEFAULT_WEIGHTS } },
		{ id: 'edge', label: 'Cold start / Edge', w: { exec: 2, compile: 4, startup: 4, call: 2, rss: 3, features: 1 } },
		{ id: 'compute', label: 'Peak compute', w: { exec: 4, compile: 0, startup: 0, call: 1, rss: 1, features: 2 } },
		{ id: 'memory', label: 'Low memory', w: { exec: 2, compile: 1, startup: 2, call: 1, rss: 4, features: 1 } },
		{ id: 'features', label: 'Broadest features', w: { exec: 1, compile: 0, startup: 0, call: 0, rss: 0, features: 4 } },
		{ id: 'az', label: 'A–Z', w: { exec: 0, compile: 0, startup: 0, call: 0, rss: 0, features: 0 } }
	];

	const applyPreset = (w: Record<WeightKey, number>) => {
		weights = { ...w };
	};
	const totalWeight = $derived(
		weights.exec + weights.compile + weights.startup + weights.call + weights.rss + weights.features
	);
	const isPresetActive = (w: Record<WeightKey, number>) =>
		SLIDERS.every((s) => weights[s.key] === w[s.key]);

	// Dropdown requirements
	let wasmSpec = $state<WasmSpecFilter>('any');
	let wasiVer = $state<WasiFilter>('any');
	let typeFilter = $state<RuntimeTypeFilter>('any');
	let ecoFilter = $state<HostFilter>('any');
	let guestLang = $state<GuestLangFilter>('any');
	let reqProposals = $state<Record<string, boolean>>({});
	let proposalsOpen = $state(false);
	let proposalsRoot = $state<HTMLDivElement>();

	// Client-side .wasm binary drop/upload inspector (full-page drag-and-drop)
	let wasmCheck = $state<WasmInspection | null>(null);
	let showIncompatible = $state(false);
	let dragDepth = $state(0);
	const draggingWasm = $derived(dragDepth > 0);
	let fileInput = $state<HTMLInputElement>();

	async function handleWasmFile(file: File | undefined | null) {
		if (!file) return;
		const buf = new Uint8Array(await file.arrayBuffer());
		wasmCheck = inspectWasmBinary(buf, file.name);
		showIncompatible = false;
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
		void handleWasmFile(e.dataTransfer.files[0]);
	}

	const GUEST_LANG_PROFILES: Record<Exclude<GuestLangFilter, 'any'>, { label: string; req: string[] }> = {
		rust: { label: 'Rust (wasm32-unknown)', req: ['bulk-memory', 'sign-extension'] },
		'rust-wasip1': { label: 'Rust (wasm32-wasip1)', req: ['wasi-p1', 'bulk-memory', 'sign-extension'] },
		'rust-wasip2': { label: 'Rust (wasm32-wasip2)', req: ['wasi-p2', 'component-model'] },
		'c-cpp': { label: 'C / C++ (wasi-sdk)', req: ['wasi-p1', 'bulk-memory', 'sign-extension', 'nontrapping-fptoint'] },
		'c-pthreads': { label: 'C / C++ (pthreads)', req: ['threads', 'bulk-memory', 'sign-extension', 'nontrapping-fptoint'] },
		'go-tinygo': { label: 'Go / TinyGo (wasip1)', req: ['wasi-p1', 'bulk-memory', 'sign-extension'] },
		zig: { label: 'Zig', req: ['bulk-memory', 'sign-extension', 'nontrapping-fptoint'] },
		assemblyscript: { label: 'AssemblyScript', req: ['bulk-memory', 'sign-extension', 'nontrapping-fptoint'] },
		moonbit: { label: 'MoonBit (WasmGC)', req: ['gc', 'tail-call', 'reference-types', 'bulk-memory'] },
		'kotlin-dart': { label: 'Kotlin / Dart (WasmGC)', req: ['gc', 'exceptions', 'tail-call', 'reference-types'] },
		'ocaml-scheme': { label: 'OCaml / Scheme (WasmGC)', req: ['gc', 'tail-call', 'exceptions', 'reference-types'] }
	};
	const GUEST_LANG_OPTS: [GuestLangFilter, string][] = [
		['any', 'Compiled from: any'],
		...(Object.entries(GUEST_LANG_PROFILES).map(([k, v]) => [k, v.label]) as [GuestLangFilter, string][])
	];

	const WASM_SPEC_OPTS: [WasmSpecFilter, string][] = [
		['any', 'Any Wasm spec'],
		['1.0', 'Wasm 1.0 (MVP)'],
		['2.0', 'Wasm 2.0'],
		['3.0', 'Wasm 3.0']
	];
	const WASI_OPTS: [WasiFilter, string][] = [
		['any', 'Any WASI'],
		['wasi-p1', 'WASI 0.1 (Preview 1)'],
		['wasi-p2', 'WASI 0.2 (Preview 2)'],
		['wasi-p3', 'WASI 0.3 (Preview 3)']
	];
	const TYPE_OPTS: [RuntimeTypeFilter, string][] = [
		['any', 'All types'],
		['native', 'Native (no FFI)'],
		['binding', 'Via bindings (FFI / cgo)'],
		['jit', 'JIT / Compiler'],
		['aot', 'AOT / Transpiler'],
		['interpreter', 'Interpreter']
	];
	const ECO_OPTS: [HostFilter, string][] = [
		['any', 'Any host language'],
		['Systems', 'Systems (C/C++/Rust/Zig)'],
		['Go', 'Go (native + bindings)'],
		['JS', 'JS (native + bindings)'],
		['JVM', 'JVM (native + bindings)'],
		['Python', 'Python (bindings)'],
		['.NET', '.NET (bindings)']
	];
	const PROPOSAL_OPTS: [string, string][] = [
		['simd', 'Fixed-width SIMD'],
		['relaxed-simd', 'Relaxed SIMD'],
		['gc', 'WasmGC'],
		['memory64', 'Memory64'],
		['threads', 'Threads'],
		['tail-call', 'Tail Call'],
		['exceptions', 'Exception Handling'],
		['multi-memory', 'Multiple Memories'],
		['reference-types', 'Reference Types'],
		['wide-arithmetic', 'Wide Arithmetic'],
		['component-model', 'Component Model']
	];

	const activeProposals = $derived(Object.entries(reqProposals).filter(([, on]) => on).map(([id]) => id));
	const toggleProposal = (id: string) => {
		reqProposals = { ...reqProposals, [id]: !reqProposals[id] };
	};
	const hasAnyFilter = $derived(
		!isPresetActive(DEFAULT_WEIGHTS) ||
			wasmSpec !== 'any' ||
			wasiVer !== 'any' ||
			typeFilter !== 'any' ||
			ecoFilter !== 'any' ||
			guestLang !== 'any' ||
			activeProposals.length > 0 ||
			wasmCheck != null ||
			Boolean(ui.q.trim())
	);

	function resetAll() {
		weights = { ...DEFAULT_WEIGHTS };
		wasmSpec = 'any';
		wasiVer = 'any';
		typeFilter = 'any';
		ecoFilter = 'any';
		guestLang = 'any';
		reqProposals = {};
		wasmCheck = null;
		showIncompatible = false;
		ui.q = '';
	}

	const rows = $derived.by(() => {
		const s = { ...ui.scope, hide: {}, cohortMode: 'per-engine' as const };
		const q = ui.q.trim().toLowerCase();
		const featScores = new Map(featureSupport(s).engines.map((e) => [e.c.rt, e]));
		const entries = enabledAdapters().flatMap((a) => {
			if (a.id === 'wago') {
				return [
					{
						key: 'wago-go',
						displayName: 'Wago (Go)',
						a: { ...a, backends: (a.backends ?? []).filter((b) => b.id !== 'tinygo') },
						cfgMatch: (c: (typeof CFG)[number]) => c.rt === 'wago' && c.be !== 'tinygo'
					},
					{
						key: 'wago-tinygo',
						displayName: 'Wago (TinyGo)',
						a: { ...a, backends: (a.backends ?? []).filter((b) => b.id === 'tinygo') },
						cfgMatch: (c: (typeof CFG)[number]) => c.rt === 'wago' && c.be === 'tinygo'
					}
				];
			}
			return [{ key: a.id, displayName: a.name, a, cfgMatch: (c: (typeof CFG)[number]) => c.rt === a.id }];
		});

		const base = entries.map(({ key, displayName, a, cfgMatch }) => {
			const cfgs = CFG.filter((c) => cfgMatch(c) && isVisible(s, c));
			const allCfgs = CFG.filter((c) => cfgMatch(c));
			const primary = cfgs[0] ?? allCfgs[0];
			const bestOf = (fn: (c: (typeof CFG)[number]) => number | null) => {
				let best: number | null = null;
				for (const c of cfgs) {
					const v = fn(c);
					if (v != null && Number.isFinite(v) && v > 0 && (best == null || v < best)) best = v;
				}
				return best;
			};
			const compile = bestOf((c) => absOf(s, 'lat', c.id, 0)?.v ?? null);
			const startup = bestOf((c) => combinedLatency(s, c, [0, 1])?.total ?? null);
			const steady = bestOf((c) => absOf(s, 'lat', c.id, 3)?.v ?? null);
			const e2e = bestOf((c) => combinedLatency(s, c, [0, 1, 2])?.total ?? null);
			const callLat = bestOf((c) => {
				const vals = CALL_PATHS.map((p) => viewCell(s.machine, s.snapshot || 's1', p.id, c.id, 'steady'));
				if (!vals.every((x) => x.st === 'ok' && x.v != null && Number.isFinite(x.v) && x.v > 0)) return null;
				return vals.reduce((acc, x) => acc + x.v!, 0);
			});
			const rss = bestOf((c) => absOf(s, 'mem', c.id, 2)?.v ?? absOf(s, 'mem', c.id, 3)?.v ?? null);
			const feat = featScores.get(a.id);

			const kinds = new Set<string>(
				(a.backends ?? []).map((b) => (b.kind || '').toLowerCase()).concat(allCfgs.map((c) => execOf(c)))
			);
			const hasAot = (a.backends ?? []).some((b) => /aot/i.test(b.kind || ''));
			const hasInterp = kinds.has('interpreter');
			const hasJit = (a.backends ?? []).some((b) => /jit/i.test(b.kind || '')) || (kinds.has('compiler') && !hasAot);

			const supportsFeat = (fid: string, allowNa = false) => {
				const d = declaredFeature(a.id, fid);
				if (d) {
					if (d.status === 'default' || d.status === 'flag' || d.status === 'plugin') return true;
					if (allowNa && d.status === 'na') return true;
				}
				const f = FEATS.find((x) => x.id === fid);
				if (f) {
					const code = supportOf(a.id, f, s);
					if (code === 'y' || code === 'f') return true;
				}
				return false;
			};

			const supportsWasmSpec = (spec: WasmSpecFilter) => {
				if (spec === 'any') return true;
				if (spec === '1.0') return true; // All Wasm runtimes implement Wasm 1.0 MVP
				const ids = SPEC_IDS[spec];
				return ids.every((fid) => supportsFeat(fid, true));
			};

			return {
				key,
				displayName,
				a,
				primary,
				cfgs,
				compile,
				startup,
				steady,
				e2e,
				callLat,
				rss,
				feat,
				hasAot,
				hasInterp,
				hasJit,
				supportsFeat,
				supportsWasmSpec
			};
		});

		// Log-scale normalization ranges across all measured runtimes for weighted scoring.
		const logRange = (vals: (number | null)[]) => {
			const good = vals.filter((v): v is number => v != null && Number.isFinite(v) && v > 0).map((v) => Math.log10(v));
			if (good.length < 2) return null;
			return { min: Math.min(...good), max: Math.max(...good) };
		};
		const rExec = logRange(base.map((x) => x.steady));
		const rComp = logRange(base.map((x) => x.compile));
		const rStart = logRange(base.map((x) => x.startup));
		const rCall = logRange(base.map((x) => x.callLat));
		const rRss = logRange(base.map((x) => x.rss));

		const normLow = (v: number | null, r: { min: number; max: number } | null) => {
			if (v == null || !r || r.max <= r.min) return null;
			return Math.max(0, Math.min(1, 1 - (Math.log10(v) - r.min) / (r.max - r.min)));
		};

		const scored = base.map((item) => {
			let score: number | null = null;
			if (totalWeight > 0) {
				let sum = 0;
				let wUsed = 0;
				const add = (w: number, n: number | null) => {
					if (w <= 0) return;
					if (n != null) {
						sum += w * n;
						wUsed += w;
					}
				};
				add(weights.exec, normLow(item.steady, rExec));
				add(weights.compile, normLow(item.compile, rComp));
				add(weights.startup, normLow(item.startup, rStart));
				add(weights.call, normLow(item.callLat, rCall));
				add(weights.rss, normLow(item.rss, rRss));
				add(weights.features, item.feat ? item.feat.rate : null);
				// Penalize missing prioritized metrics slightly so unmeasured runtimes don't float above measured ones.
				if (wUsed > 0) {
					const completeness = wUsed / totalWeight;
					score = Math.round((sum / wUsed) * (0.55 + 0.45 * completeness) * 100);
				}
			}
			return { ...item, score };
		});

		const guestReq = guestLang !== 'any' ? GUEST_LANG_PROFILES[guestLang].req : [];
		const wasmReq = wasmCheck && !wasmCheck.error ? wasmCheck.features : [];

		const withBinding = scored.map((r) => {
			const matchedBinding =
				ecoFilter !== 'any' && r.a.ecosystem !== ecoFilter
					? (r.a.bindings ?? []).find((b) => b.ecosystem === ecoFilter) ?? null
					: null;
			const isNativeHost = ecoFilter === 'any' || r.a.ecosystem === ecoFilter;

			// Evaluate exact compatibility against an uploaded .wasm binary (default vs flag/plugin vs missing).
			let wasmCompat: { status: 'ok' | 'flag' | 'missing'; flags: string[]; missing: string[] } | null = null;
			if (wasmCheck && !wasmCheck.error) {
				const missing: string[] = [];
				const flags: string[] = [];
				for (const fid of wasmReq) {
					if (!r.supportsFeat(fid, false)) {
						missing.push(FEAT_NAME[fid] || fid);
					} else {
						const d = declaredFeature(r.a.id, fid);
						if (d?.status === 'flag') flags.push(d.flag || FEAT_NAME[fid] || fid);
						else if (d?.status === 'plugin') flags.push(d.plugin || `plugin (${FEAT_NAME[fid] || fid})`);
					}
				}
				wasmCompat = {
					status: missing.length ? 'missing' : flags.length ? 'flag' : 'ok',
					flags,
					missing
				};
			}

			return { ...r, matchedBinding, isNativeHost, wasmCompat };
		});

		const filtered = withBinding.filter((r) => {
			if (ecoFilter !== 'any' && !r.isNativeHost && !r.matchedBinding) return false;
			if (typeFilter === 'native' && !r.isNativeHost) return false;
			if (typeFilter === 'binding') {
				if (ecoFilter !== 'any') {
					if (!r.matchedBinding) return false;
				} else if (!(r.a.bindings && r.a.bindings.length > 0)) {
					return false;
				}
			}
			if (typeFilter === 'jit' && !r.hasJit) return false;
			if (typeFilter === 'aot' && !r.hasAot) return false;
			if (typeFilter === 'interpreter' && !r.hasInterp) return false;
			if (!r.supportsWasmSpec(wasmSpec)) return false;
			if (wasiVer !== 'any' && !r.supportsFeat(wasiVer, false)) return false;
			if (guestReq.some((fid) => !r.supportsFeat(fid, false))) return false;
			if (activeProposals.some((fid) => !r.supportsFeat(fid, false))) return false;
			if (r.wasmCompat && r.wasmCompat.status === 'missing' && !showIncompatible) return false;
			if (q) {
				const hay = `${r.key} ${r.displayName} ${r.a.id} ${r.a.name} ${r.a.language || ''} ${r.a.license || ''} ${r.a.ecosystem || ''} ${(r.a.backends ?? []).map((b) => `${b.id} ${b.name}`).join(' ')} ${(r.a.bindings ?? []).map((b) => `${b.name} ${b.ecosystem}`).join(' ')}`.toLowerCase();
				if (!hay.includes(q)) return false;
			}
			return true;
		});

		const compatRank = (s?: 'ok' | 'flag' | 'missing') => (s === 'ok' ? 0 : s === 'flag' ? 1 : 2);
		if (totalWeight > 0) {
			filtered.sort((x, y) => {
				if (x.wasmCompat && y.wasmCompat && x.wasmCompat.status !== y.wasmCompat.status) {
					return compatRank(x.wasmCompat.status) - compatRank(y.wasmCompat.status);
				}
				const sx = x.score ?? -1;
				const sy = y.score ?? -1;
				return sy !== sx ? sy - sx : x.displayName.localeCompare(y.displayName);
			});
		} else if (ecoFilter !== 'any') {
			// Put native runtimes for the selected host ahead of FFI bindings, then A–Z.
			filtered.sort((x, y) =>
				x.isNativeHost !== y.isNativeHost ? (x.isNativeHost ? -1 : 1) : x.displayName.localeCompare(y.displayName)
			);
		} else {
			filtered.sort((x, y) => x.displayName.localeCompare(y.displayName));
		}

		return filtered;
	});

	const wasmCompatCount = $derived.by(() => {
		if (!wasmCheck || wasmCheck.error) return null;
		const compat = rows.filter((r) => r.wasmCompat && r.wasmCompat.status !== 'missing').length;
		return compat;
	});
</script>

<svelte:window
	onpointerdown={(e) => {
		if (proposalsOpen && proposalsRoot && !proposalsRoot.contains(e.target as Node)) proposalsOpen = false;
	}}
	ondragenter={onWinDragEnter}
	ondragover={onWinDragOver}
	ondragleave={onWinDragLeave}
	ondrop={onWinDrop}
/>

{#if draggingWasm}
	<div class="drop-overlay" aria-hidden="true">
		<div class="drop-overlay-box mono">
			<span class="drop-ico">↓ .wasm</span>
			<span>Drop your <strong>.wasm</strong> binary anywhere to check runtime compatibility</span>
		</div>
	</div>
{/if}

<svelte:head>
	<title>Runtimes · wasm.fyi</title>
</svelte:head>

<PageHead title="Runtimes">
	{#snippet sub()}
		{rows.length} WebAssembly {rows.length === 1 ? 'runtime' : 'runtimes'} · weight what you value, filter by spec or WASI version, and compare trade-offs.
	{/snippet}
</PageHead>

<QuadrantChart />

<section class="finder" class:dragging={draggingWasm} aria-label="Runtime finder">
	<div class="fsec">
		<div class="fhead">
			<span class="micro fg3 flab">PRIORITIES</span>
			<div class="presets">
				{#each PRESETS as p (p.id)}
					<button class="pbtn" class:on={isPresetActive(p.w)} onclick={() => applyPreset(p.w)}>{p.label}</button>
				{/each}
			</div>
			{#if hasAnyFilter}
				<button class="clear small" onclick={resetAll}>Reset</button>
			{/if}
		</div>
		<div class="sliders">
			{#each SLIDERS as sl (sl.key)}
				<label class="sl" class:on={weights[sl.key] > 0} data-tip={sl.hint}>
					<span class="sl-top">
						<span class="sl-name">{sl.label}</span>
						<span class="sl-val mono">{WEIGHT_LABELS[weights[sl.key]]}</span>
					</span>
					<input
						type="range"
						min="0"
						max="4"
						step="1"
						bind:value={weights[sl.key]}
						aria-label="{sl.label} priority weight"
					/>
					<span class="sl-ticks" aria-hidden="true">
						{#each [0, 1, 2, 3, 4] as t (t)}
							<span class:mid={t === 2} class:act={weights[sl.key] === t}></span>
						{/each}
					</span>
				</label>
			{/each}
		</div>
	</div>

	<div class="fsec frow">
		<span class="micro fg3 flab">REQUIREMENTS</span>
		<div class="drops">
			<Select options={WASM_SPEC_OPTS} value={wasmSpec} onselect={(v) => (wasmSpec = v)} label="Wasm specification" />
			<Select options={WASI_OPTS} value={wasiVer} onselect={(v) => (wasiVer = v)} label="WASI version" />

			<div class="msel" bind:this={proposalsRoot}>
				<button
					class="mtrigger"
					class:open={proposalsOpen}
					class:has={activeProposals.length > 0}
					aria-haspopup="listbox"
					aria-expanded={proposalsOpen}
					onclick={() => (proposalsOpen = !proposalsOpen)}
				>
					<span>{activeProposals.length ? `Proposals (${activeProposals.length})` : 'Proposals'}</span>
					<svg class="caret" viewBox="0 0 10 6" aria-hidden="true"><path d="M1 1l4 4 4-4" /></svg>
				</button>
				{#if proposalsOpen}
					<ul class="mlist" role="listbox" aria-multiselectable="true" transition:fly={{ y: -4, duration: 140, easing: cubicOut }}>
						{#each PROPOSAL_OPTS as [fid, label] (fid)}
							{@const checked = !!reqProposals[fid]}
							<li role="option" aria-selected={checked} onclick={() => toggleProposal(fid)} onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggleProposal(fid); } }} tabindex="0">
								<span class="tick mono" aria-hidden="true">{checked ? '✓' : ''}</span>
								<span>{label}</span>
							</li>
						{/each}
					</ul>
				{/if}
			</div>

			<Select options={GUEST_LANG_OPTS} value={guestLang} onselect={(v) => (guestLang = v)} label="Compiled from Wasm source language" />
			<Select options={TYPE_OPTS} value={typeFilter} onselect={(v) => (typeFilter = v)} label="Runtime type" />
			<Select options={ECO_OPTS} value={ecoFilter} onselect={(v) => (ecoFilter = v)} label="Host ecosystem" />
		</div>
	</div>

	<div class="fsec wasm-drop-sec">
		<input
			bind:this={fileInput}
			type="file"
			accept=".wasm,application/wasm"
			class="sr-only"
			onchange={(e) => {
				const f = (e.currentTarget as HTMLInputElement).files?.[0];
				void handleWasmFile(f);
				(e.currentTarget as HTMLInputElement).value = '';
			}}
		/>
		{#if !wasmCheck}
			<button class="drop-strip" onclick={() => fileInput?.click()}>
				<span class="drop-ico mono">↓ .wasm</span>
				<span><strong class="fg">Drop a .wasm binary here</strong> (or click to upload) to check which runtimes can run it</span>
				<span class="drop-note mono fg3">parsed locally · never uploaded</span>
			</button>
		{:else if wasmCheck.error}
			<div class="wasm-err-row">
				<span class="wasm-err mono small">{wasmCheck.error}</span>
				<button class="clear small" onclick={() => (wasmCheck = null)}>Clear</button>
			</div>
		{:else}
			<div class="wasm-info">
				<span class="mono small fg"><strong>{wasmCheck.fileName}</strong></span>
				<span class="mono micro fg3">{(wasmCheck.bytes / 1024).toFixed(1)} KiB · {wasmCheck.isComponent ? 'Component' : 'Core Wasm'}</span>
				{#if wasmCheck.producers.length}
					<span class="mono micro fg3">· {wasmCheck.producers.slice(0, 2).join(', ')}</span>
				{/if}
				{#if wasmCompatCount != null}
					<span class="mono micro fg2">· {wasmCompatCount} compatible</span>
				{/if}
			</div>
			<div class="wasm-chips">
				{#if wasmCheck.features.length}
					{#each wasmCheck.features as fid (fid)}
						<span class="wchip mono">{FEAT_NAME[fid] || fid}</span>
					{/each}
				{:else}
					<span class="wchip mono">Pure Wasm 1.0 (MVP)</span>
				{/if}
				<label class="incompat-toggle small fg3">
					<input type="checkbox" bind:checked={showIncompatible} />
					Show incompatible
				</label>
				<button class="clear small" onclick={() => { wasmCheck = null; showIncompatible = false; }}>Clear file</button>
			</div>
		{/if}
	</div>
</section>

{#if glorpFeed.snapshot}
	<div class="glorp-toolbar">
		<span class="small fg3">Glorp correctness · pass rate among attempted workloads</span>
		<GlorpPlatform platforms={glorpPlatformOptions} platform={glorpPlatform} onchange={(value) => selectedGlorpPlatform = value} />
		<a class="link small" href={glorpRunLink(glorpFeed.snapshot)}>Tracker run ↗</a>
	</div>
{:else if glorpFeed.status === 'error'}
	<p class="small fg3">Glorp results unavailable. <button class="link" onclick={loadGlorpFeed}>Retry</button></p>
{/if}
<div class="grid">
	{#each rows as r (r.key)}
		{@const backend = r.a.backends?.find((b) => b.default) ?? r.a.backends?.[0]}
		{@const glorp = backend && glorpByTarget.get(`${r.a.id}-${backend.id}`)}
		<article class="card">
			<div class="chead">
				<div class="ctitle">
					{#if r.primary}
						<Swatch marker={r.primary} size={9} />
					{:else if r.a.color}
						<span class="dot" style:background={r.a.color}></span>
					{/if}
					<a class="name" href={siteHref(`/runtimes/${r.a.id}`)}>{r.displayName}</a>
				</div>
				{#if r.score != null}
					<span class="score mono" style:background={heatPassRate(r.score, 100)} data-tip="Weighted match score from your priority sliders">
						{r.score}
					</span>
				{/if}
			</div>
			<div class="meta micro fg3">
				{[r.a.language, r.a.license].filter(Boolean).join(' · ')}
			</div>
			{#if r.wasmCompat}
				<div class="compat-banner mono" class:ok={r.wasmCompat.status === 'ok'} class:flag={r.wasmCompat.status === 'flag'} class:miss={r.wasmCompat.status === 'missing'}>
					{#if r.wasmCompat.status === 'ok'}
						✓ Runs out of the box
					{:else if r.wasmCompat.status === 'flag'}
						⚑ Needs: {r.wasmCompat.flags.join(', ')}
					{:else}
						✕ Missing: {r.wasmCompat.missing.join(', ')}
					{/if}
				</div>
			{/if}
			{#if r.matchedBinding}
				<div class="bind-banner mono">
					{#if r.matchedBinding.url}
						<a href={r.matchedBinding.url} target="_blank" rel="noopener">
							Binding · {r.matchedBinding.name}{#if r.matchedBinding.mechanism} ({r.matchedBinding.mechanism}){/if} ↗
						</a>
					{:else}
						<span>Binding · {r.matchedBinding.name}{#if r.matchedBinding.mechanism} ({r.matchedBinding.mechanism}){/if}</span>
					{/if}
				</div>
			{:else if ecoFilter !== 'any'}
				<div class="native-banner mono">Native {ecoFilter} runtime</div>
			{/if}
			{#if r.a.backends?.length}
				<div class="backends">
					{#each r.a.backends as b (b.id)}
						<span class="btag mono">{b.name}</span>
					{/each}
				</div>
			{/if}
			<dl class="stats mono">
				<div>
					<dt>Startup</dt>
					<dd>{r.startup != null ? fmtU(r.startup, 'ms') : '—'}</dd>
				</div>
				<div>
					<dt>Steady</dt>
					<dd>{r.steady != null ? fmtU(r.steady, 'ms') : '—'}</dd>
				</div>
				<div>
					<dt>Cold start</dt>
					<dd>{r.e2e != null ? fmtU(r.e2e, 'ms') : '—'}</dd>
				</div>
				<div>
					<dt>Call latency</dt>
					<dd>{r.callLat != null ? fmtU(r.callLat, 'ms') : '—'}</dd>
				</div>
				<div>
					<dt>Peak RSS</dt>
					<dd>{r.rss != null ? fmtU(r.rss, 'MiB') : '—'}</dd>
				</div>
				<div>
					<dt>Spec tests</dt>
					<dd>{r.feat ? `${r.feat.passed}/${r.feat.total}` : '—'}</dd>
				</div>
			</dl>
			{#if glorp}
				<div class="glorp-card">
					<a class="link small" href={siteHref(`/runtimes/${r.a.id}#glorp`)}>
						Glorp · {backend?.name}{glorp.runtime_version ? ` · ${glorp.runtime_version}` : ''}
					</a>
					{#if glorp.status !== 'reported' && glorp.status !== 'reused'}
						<span class="small fg3">{glorp.status.replaceAll('-', ' ')}</span>
					{/if}
					<GlorpScores row={glorp} />
				</div>
			{/if}
			<div class="cfoot">
				<a class="link small" href={siteHref(`/runtimes/${r.a.id}`)}>Profile →</a>
				{#if r.primary}
					<a class="link small fg2" href={siteHref(`/compare?a=${encodeURIComponent(r.primary.id)}`)}>Compare</a>
				{/if}
			</div>
		</article>
	{:else}
		<p class="empty small fg3">No runtimes match the current filters.</p>
	{/each}
</div>

<style>
	.glorp-toolbar { display: flex; align-items: center; flex-wrap: wrap; gap: 0.5rem 1rem; margin: 1rem 0; }
	.glorp-card { display: grid; gap: 0.35rem; padding: 0.6rem 0; }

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
	.finder {
		display: flex;
		flex-direction: column;
		border: 1px solid var(--line);
		background: var(--bg2);
		transition: border-color 0.14s ease;
	}
	.finder.dragging {
		border-style: dashed;
		border-color: var(--fg2);
	}
	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		padding: 0;
		margin: -1px;
		overflow: hidden;
		clip: rect(0, 0, 0, 0);
		border: 0;
	}
	.wasm-drop-sec {
		background: var(--bg);
		gap: 8px;
	}
	.drop-strip {
		width: 100%;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 12px;
		padding: 8px 12px;
		border: 1px dashed var(--line2);
		background: var(--bg2);
		color: var(--fg2);
		font-size: 12px;
		cursor: pointer;
		text-align: left;
	}
	.drop-strip:hover {
		border-color: var(--fg2);
		background: var(--bg3);
	}
	.drop-ico {
		padding: 1px 7px;
		font-size: 11px;
		border: 1px solid var(--line2);
		background: var(--bg);
		color: var(--fg);
	}
	.drop-note {
		margin-left: auto;
		font-size: 11px;
	}
	.wasm-err-row {
		display: flex;
		align-items: center;
		gap: 10px;
	}
	.wasm-info {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 6px;
	}
	.wasm-chips {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 5px;
	}
	.wchip {
		font-size: 10.5px;
		padding: 1px 6px;
		border: 1px solid var(--line2);
		background: var(--bg2);
		color: var(--fg);
	}
	.incompat-toggle {
		display: inline-flex;
		align-items: center;
		gap: 5px;
		margin-left: auto;
		cursor: pointer;
	}
	.wasm-err {
		color: var(--st-fail);
	}
	.compat-banner {
		font-size: 10.5px;
		padding: 2px 7px;
		border: 1px solid var(--line);
		align-self: flex-start;
	}
	.compat-banner.ok {
		background: oklch(0.76 0.13 160 / 0.16);
		border-color: oklch(0.76 0.13 160 / 0.5);
		color: var(--fg);
	}
	.compat-banner.flag {
		background: oklch(0.78 0.14 75 / 0.16);
		border-color: oklch(0.78 0.14 75 / 0.5);
		color: var(--fg);
	}
	.compat-banner.miss {
		background: oklch(0.68 0.16 25 / 0.16);
		border-color: oklch(0.68 0.16 25 / 0.5);
		color: var(--fg2);
	}
	.fsec {
		padding: 12px 14px;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}
	.fsec + .fsec {
		border-top: 1px solid var(--line);
	}
	.fhead {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 12px;
	}
	.flab {
		letter-spacing: 0.08em;
		min-width: 96px;
		flex: none;
	}
	.presets {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
	}
	.pbtn {
		padding: 2px 8px;
		font-size: 11px;
		border: 1px solid var(--line);
		background: var(--bg);
		color: var(--fg3);
		cursor: pointer;
	}
	.pbtn:hover {
		color: var(--fg);
		border-color: var(--line2);
	}
	.pbtn.on {
		color: var(--fg);
		background: var(--bg3);
		border-color: var(--fg3);
	}
	.clear {
		margin-left: auto;
		color: var(--fg3);
		padding: 2px 8px;
		border: 1px solid var(--line);
		background: var(--bg);
		cursor: pointer;
	}
	.clear:hover {
		color: var(--fg);
		border-color: var(--fg3);
	}
	.sliders {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
		gap: 10px 16px;
	}
	.sl {
		display: flex;
		flex-direction: column;
		gap: 5px;
		padding: 7px 10px;
		border: 1px solid var(--line);
		background: var(--bg);
	}
	.sl.on {
		border-color: var(--line2);
	}
	.sl-top {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 6px;
		font-size: 11.5px;
	}
	.sl-name {
		color: var(--fg2);
	}
	.sl.on .sl-name {
		color: var(--fg);
		font-weight: 500;
	}
	.sl-val {
		font-size: 10.5px;
		color: var(--fg3);
	}
	.sl.on .sl-val {
		color: var(--fg);
	}
	.sl input[type='range'] {
		width: 100%;
		margin: 0;
		accent-color: var(--fg);
		cursor: pointer;
	}
	.sl-ticks {
		display: flex;
		justify-content: space-between;
		padding: 0 7px;
	}
	.sl-ticks span {
		width: 1px;
		height: 4px;
		background: var(--line2);
	}
	.sl-ticks span.mid {
		height: 6px;
		background: var(--fg3);
	}
	.sl-ticks span.act {
		background: var(--fg);
	}
	.bind-banner {
		font-size: 10.5px;
		padding: 2px 6px;
		border: 1px dashed var(--line2);
		background: var(--bg);
		color: var(--fg2);
		align-self: flex-start;
	}
	.bind-banner a {
		color: inherit;
		text-decoration: none;
	}
	.bind-banner a:hover {
		color: var(--fg);
		text-decoration: underline;
	}
	.native-banner {
		font-size: 10.5px;
		padding: 2px 6px;
		border: 1px solid var(--line);
		background: var(--bg);
		color: var(--fg3);
		align-self: flex-start;
	}
	.frow {
		flex-direction: row;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 12px;
	}
	.drops {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px;
	}
	.msel {
		position: relative;
		display: inline-flex;
	}
	.mtrigger {
		display: inline-flex;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
		padding: 3px 9px;
		font-size: 12px;
		color: var(--fg);
		background: var(--bg2);
		border: 1px solid var(--line2);
		cursor: pointer;
	}
	.mtrigger.has {
		border-color: var(--fg3);
		background: var(--bg3);
	}
	.mtrigger:hover,
	.mtrigger.open {
		border-color: var(--fg3);
	}
	.caret {
		width: 9px;
		height: 6px;
		flex: none;
		fill: none;
		stroke: var(--fg3);
		stroke-width: 1.4;
		transition: transform 0.2s cubic-bezier(0.2, 0.8, 0.2, 1);
	}
	.mtrigger.open .caret {
		transform: rotate(180deg);
	}
	.mlist {
		position: absolute;
		top: calc(100% + 3px);
		left: 0;
		z-index: 60;
		min-width: 190px;
		max-height: 280px;
		overflow: auto;
		margin: 0;
		padding: 3px 0;
		list-style: none;
		background: var(--bg2);
		border: 1px solid var(--line2);
		box-shadow: 0 10px 28px rgb(0 0 0 / 0.28);
	}
	.mlist li {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 5px 12px 5px 8px;
		font-size: 12px;
		white-space: nowrap;
		color: var(--fg2);
		cursor: pointer;
	}
	.mlist li:hover {
		background: var(--line2);
		color: var(--fg);
	}
	.mlist li[aria-selected='true'] {
		color: var(--fg);
	}
	.tick {
		width: 12px;
		text-align: center;
		color: var(--fg3);
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
		gap: 10px;
	}
	.card {
		border: 1px solid var(--line);
		background: var(--bg2);
		padding: 13px 15px;
		display: flex;
		flex-direction: column;
		gap: 8px;
		transition: border-color 0.14s ease;
	}
	.card:hover {
		border-color: var(--line2);
	}
	.chead {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
	}
	.ctitle {
		display: flex;
		align-items: center;
		gap: 8px;
		min-width: 0;
	}
	.dot {
		width: 9px;
		height: 9px;
		display: inline-block;
		flex: none;
	}
	.name {
		font-size: 14px;
		font-weight: 600;
		color: var(--fg);
		text-decoration: none;
	}
	.name:hover {
		text-decoration: underline;
	}
	.score {
		font-size: 11px;
		font-weight: 600;
		padding: 1px 6px;
		border: 1px solid var(--line2);
		color: var(--fg);
		flex: none;
	}
	.backends {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
	}
	.btag {
		font-size: 10px;
		padding: 1px 5px;
		border: 1px solid var(--line);
		color: var(--fg2);
		background: var(--bg);
	}
	.stats {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 6px 8px;
		margin: 2px 0 0;
		padding-top: 8px;
		border-top: 1px solid var(--line);
	}
	.stats div {
		display: flex;
		flex-direction: column;
		gap: 1px;
	}
	.stats dt {
		font-family: var(--sans);
		font-size: 10px;
		color: var(--fg3);
	}
	.stats dd {
		margin: 0;
		font-size: 11.5px;
		color: var(--fg);
	}
	.cfoot {
		margin-top: auto;
		padding-top: 6px;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
	}
	.link {
		color: var(--fg);
		text-decoration: none;
	}
	.link:hover {
		text-decoration: underline;
	}
	.empty {
		grid-column: 1 / -1;
		padding: 24px 0;
	}
</style>
