<script lang="ts">
	/** Headline cards for the Features page: spec test breadth and pass rate (testing only). */
	import type { CfgId } from '$lib/data/types';
	import { featureSupport } from '$lib/feature-leaders';
	import { ui } from '$lib/state.svelte';
	import { apiView } from '$lib/api/controller.svelte';
	import { tipCard } from '$lib/tip';
	import LeaderCards, { type LeaderCard, type LeaderPlace } from './LeaderCards.svelte';

	let { cols: _cols = [] }: { cols?: CfgId[] } = $props();

	/** Places from scores; equal scores share a place. `higher` decides the direction. */
	function rank<T>(items: T[], score: (x: T) => number, higher: boolean) {
		const sorted = [...items].sort((a, b) => (higher ? score(b) - score(a) : score(a) - score(b)));
		return sorted.map((x, i) => ({ x, place: sorted.findIndex((y) => score(y) === score(x)) + 1, index: i }));
	}
	const ordinal = (n: number) => (n === 1 ? '1st' : n === 2 ? '2nd' : n === 3 ? '3rd' : `${n}th`);
	const scrollToMatrix = () => document.getElementById('features-matrix')?.scrollIntoView({ behavior: 'smooth', block: 'start' });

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

		return ([
			supportCard('Broadest support', (e) => e.full, (e) => `${e.full} / ${families}`, [
				'Feature families where every spec test passed on the latest measured version',
				'Single-shot exact oracle & trap checks; a family with any failed or unsupported test does not count',
				'Fast spec conformance suite, not full WebAssembly official spec test suite'
			]),
			supportCard('Spec test pass rate', (e) => e.rate, (e) => `${(e.rate * 100).toFixed(1)}%`, [
				'Passed ÷ total spec tests across every feature family, latest measured version',
				'Counts partial families too, unlike Broadest support'
			])
		] as LeaderCard[]).map((c) => ({ ...c, loading: !apiView.ready }));
	});
</script>

<LeaderCards {cards} id="feature-leader-results" />
