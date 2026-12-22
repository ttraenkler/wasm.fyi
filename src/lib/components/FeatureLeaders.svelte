<script lang="ts">
	/** Headline cards for the Features page: spec test breadth, pass rate, and feature perf leaders. */
	import { onMount } from 'svelte';
	import type { CfgId } from '$lib/data/types';
	import { featureSupport } from '$lib/feature-leaders';
	import { featurePerf, visibleFeaturePerfEngines } from '$lib/feature-perf.svelte';
	import { fmtU, relative } from '$lib/format';
	import { ui } from '$lib/state.svelte';
	import { apiView } from '$lib/api/controller.svelte';
	import { tipCard, tipWho } from '$lib/tip';
	import LeaderCards, { type LeaderCard, type LeaderPlace } from './LeaderCards.svelte';

	let { cols: _cols = [] }: { cols?: CfgId[] } = $props();

	onMount(() => {
		void featurePerf.ensure(ui.machine);
	});
	$effect(() => {
		void featurePerf.ensure(ui.machine);
	});

	/** Places from scores; equal scores share a place. `higher` decides the direction. */
	function rank<T>(items: T[], score: (x: T) => number, higher: boolean) {
		const sorted = [...items].sort((a, b) => (higher ? score(b) - score(a) : score(a) - score(b)));
		return sorted.map((x, i) => ({ x, place: sorted.findIndex((y) => score(y) === score(x)) + 1, index: i }));
	}
	const ordinal = (n: number) => (n === 1 ? '1st' : n === 2 ? '2nd' : n === 3 ? '3rd' : `${n}th`);
	const scrollToMatrix = () => document.getElementById('features-matrix')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
	const scrollToPerf = () => document.getElementById('feature-perf')?.scrollIntoView({ behavior: 'smooth', block: 'start' });

	function tierPerfCard(label: string, specPrefix: string, note: string): LeaderCard {
		const payload = featurePerf.payload;
		const tierGroups = (payload?.features ?? []).filter((g) => g.spec.startsWith(specPrefix));
		const workloadIds = tierGroups.flatMap((g) => g.workloads.map((w) => ({ fid: g.id, wid: w.id })));
		const matched = visibleFeaturePerfEngines(payload, ui.scope.hide);
		const ranked: { cfg: (typeof matched)[number]['cfg']; ms: number }[] = [];
		if (workloadIds.length > 0) {
			for (const { cfg, row } of matched) {
				const vals: number[] = [];
				for (const { fid, wid } of workloadIds) {
					const wc = row.features[fid]?.workloads[wid];
					if (wc?.status === 'ok' && wc.steady_ms != null && wc.steady_ms > 0) {
						vals.push(wc.steady_ms);
					}
				}
				if (vals.length === workloadIds.length) {
					const ms =
						ui.average === 'mean'
							? vals.reduce((a, b) => a + b, 0) / vals.length
							: Math.exp(vals.reduce((a, b) => a + Math.log(b), 0) / vals.length);
					ranked.push({ cfg, ms });
				}
			}
		}
		ranked.sort((a, b) => a.ms - b.ms);
		const places: LeaderPlace[] = ranked.map((r, i) => ({
			place: i + 1,
			who: r.cfg,
			value: `~${fmtU(r.ms, 'ms')}`,
			tip: tipCard({
				kicker: `${label} · ${ordinal(i + 1)}`,
				who: tipWho(r.cfg),
				value: `~${fmtU(r.ms, 'ms')}`,
				sub: i > 0 ? `${relative(r.ms / ranked[0].ms, ui.deltaFormat)} vs 1st · ${workloadIds.length}/${workloadIds.length} passed` : `leader · ${workloadIds.length}/${workloadIds.length} passed`
			})
		}));
		return {
			label,
			points: [
				note,
				`${ui.average === 'mean' ? 'Arithmetic' : 'Geometric'} mean steady execution across all ${workloadIds.length} ${specPrefix} workloads`,
				'Requires 100% pass rate on the tier for a fair apples-to-apples cohort'
			],
			onselect: scrollToPerf,
			places,
			loading: featurePerf.loading && !payload,
			empty: featurePerf.loading && !payload
				? { title: 'Loading…', sub: 'Fetching feature performance results.' }
				: { title: 'No complete engine', sub: `No visible engine passed all ${specPrefix} workloads on this machine.` }
		};
	}

	const cards = $derived.by((): LeaderCard[] => {
		const s = ui.scope;
		const { families, engines } = featureSupport(s);
		const supportCard = (label: string, score: (e: (typeof engines)[number]) => number, value: (e: (typeof engines)[number]) => string, points: string[]): LeaderCard => ({
			label,
			points,
			onselect: scrollToMatrix,
			places: rank(engines, score, true).map(({ x, place }): LeaderPlace => ({
				place,
				who: x.c,
				value: value(x),
				tip: tipCard({
					title: `${label} · ${ordinal(place)}`,
					who: { rt: x.c.rt, be: x.c.be, col: x.c.col, hollow: x.c.hollow, pattern: x.c.pattern, ver: x.release || undefined },
					value: value(x),
					sub: `${x.passed}/${x.total} spec tests`
				})
			})),
			loading: !apiView.ready,
			empty: !apiView.ready
				? { title: 'Loading…', sub: 'Fetching feature test results.' }
				: { title: 'Not collected', sub: 'No engine has measured feature test results on this machine yet.' }
		});

		return [
			supportCard('Broadest support', (e) => e.full, (e) => `${e.full} / ${families}`, [
				'Feature families where every spec test passed on the latest measured version',
				'Single-shot exact oracle & trap checks; a family with any failed or unsupported test does not count',
				'Fast spec conformance suite, not full WebAssembly official spec test suite'
			]),
			supportCard('Spec test pass rate', (e) => e.rate, (e) => `${(e.rate * 100).toFixed(1)}%`, [
				'Passed ÷ total spec tests across every feature family, latest measured version',
				'Counts partial families too, unlike Broadest support'
			]),
			tierPerfCard('Fastest Wasm 2.0', 'Wasm 2.0', 'Steady execution across all 7 Wasm 2.0 features (SIMD, bulk memory, reference types, multi-value, etc.)'),
			tierPerfCard('Fastest Wasm 3.0', 'Wasm 3.0', 'Steady execution across all 8 Wasm 3.0 features (GC, tail calls, relaxed SIMD, memory64, exceptions, etc.)')
		];
	});
</script>

<LeaderCards {cards} id="feature-leader-results" />
