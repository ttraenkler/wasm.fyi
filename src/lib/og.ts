// Open Graph identity for every page: which share image it uses and the text
// shown in link previews. Shared by the page <head>, the image endpoint and the
// head manifest the production host injects into the application shell.
import { PROPS } from './data/features';
import type { ProposalId } from './data/types';
import { workloadName } from './format';
import { PROPOSAL_IDS } from './links';
import { SITE_DESCRIPTION, SITE_ORIGIN } from './site';

export const OG_WIDTH = 1200;
export const OG_HEIGHT = 630;

export interface OgPage {
	title: string;
	description: string;
}

/** Share-card text: a small kicker, a headline (`\n` marks line breaks) and a subtitle. */
export interface OgCard {
	kicker: string;
	headline: string;
	subtitle: string;
	/** Path shown in the card footer. */
	path: string;
}

export type StaticOgSlug = 'home' | 'benchmarks' | 'features' | 'runtimes' | 'compare' | 'health';
export type OgSlug = StaticOgSlug | 'workload' | ProposalId;

/** Static pages, keyed by image slug. */
export const OG_PAGES: Record<StaticOgSlug, OgPage & { card: OgCard }> = {
	home: {
		title: 'wasm.fyi — The reference for WebAssembly runtimes',
		description: SITE_DESCRIPTION,
		card: { kicker: 'WebAssembly runtimes', headline: 'The reference for\nWebAssembly runtimes.', subtitle: 'Independent benchmarks and WebAssembly feature testing.', path: '' }
	},
	benchmarks: {
		title: 'Benchmarks · wasm.fyi',
		description: 'Compilation, instantiation, execution, and memory for WebAssembly runtimes across real programs and microbenchmarks.',
		card: { kicker: 'Benchmarks', headline: 'Benchmarks', subtitle: 'Compilation, instantiation, execution, and memory across real programs.', path: '/benchmarks' }
	},
	features: {
		title: 'Features · wasm.fyi',
		description: 'Latest runtime spec conformance tests and declared WebAssembly proposal support across engines.',
		card: { kicker: 'Features', headline: 'Feature support', subtitle: 'Latest runtime spec conformance tests and declared proposal support.', path: '/features' }
	},
	runtimes: {
		title: 'Runtimes · wasm.fyi',
		description: 'Compare WebAssembly runtimes by host ecosystem, execution model, performance, memory, and proposal support.',
		card: { kicker: 'Runtimes', headline: 'WebAssembly\nruntimes', subtitle: 'Filter by ecosystem, execution model, required features, and use case.', path: '/runtimes' }
	},
	compare: {
		title: 'Compare · wasm.fyi',
		description: 'Head-to-head WebAssembly runtime comparisons, feature diffs, and startup vs throughput break-even scaling.',
		card: { kicker: 'Compare', headline: 'Head-to-head\n& scaling', subtitle: 'Side-by-side runtime speedups, feature diffs, and break-even curves.', path: '/compare' }
	},
	health: {
		title: 'Health · wasm.fyi',
		description: 'Collection status for every machine, runtime and workload behind wasm.fyi.',
		card: { kicker: 'Health', headline: 'Collection health', subtitle: 'Status for every machine, runtime and workload behind the numbers.', path: '/health' }
	}
};

/** Workload detail pages share one card; `{name}` is the workload's display name. */
export const OG_WORKLOAD = {
	title: '{name} · wasm.fyi',
	description: '{name}: compilation, instantiation, execution, and memory measured across WebAssembly runtimes.',
	card: { kicker: 'Workload', headline: 'Workload\nbenchmarks', subtitle: 'One program, every runtime: startup, execution, and memory.', path: '/bench' } satisfies OgCard
};

const fill = (template: string, name: string) => template.replaceAll('{name}', name);

function proposalPage(id: ProposalId): OgPage & { card: OgCard } {
	const p = PROPS[id];
	const sub = p.q || p.long;
	return {
		title: `${p.title} · wasm.fyi`,
		description: `${p.long}. Spec conformance tests and declared runtime support.`,
		card: { kicker: `Proposal · ${p.ver.replace(/\s*\(.*\)/, '')}`, headline: p.title, subtitle: sub, path: '/' + id }
	};
}

/** Every image the endpoint renders. */
export function ogSlugs(): OgSlug[] {
	return [...(Object.keys(OG_PAGES) as OgSlug[]), 'workload', ...PROPOSAL_IDS];
}

/** Card text for an image slug. */
export function ogCard(slug: OgSlug): OgCard {
	if (PROPOSAL_IDS.includes(slug as ProposalId)) return proposalPage(slug as ProposalId).card;
	if (slug === 'workload') return OG_WORKLOAD.card;
	return OG_PAGES[slug as keyof typeof OG_PAGES].card;
}

/** Image slug and preview text for a route. */
export function ogFor(routeId: string | null, params: Record<string, string>): OgPage & { slug: OgSlug } {
	if (routeId === '/[proposal=proposal]' && PROPOSAL_IDS.includes(params.proposal as ProposalId)) {
		const { title, description } = proposalPage(params.proposal as ProposalId);
		return { slug: params.proposal as ProposalId, title, description };
	}
	if (routeId === '/bench/[...id]' && params.id) {
		const name = workloadName(params.id.replace(/\/$/, ''));
		return { slug: 'workload', title: fill(OG_WORKLOAD.title, name), description: fill(OG_WORKLOAD.description, name) };
	}
	if (routeId === '/runtimes/[id]' && params.id) {
		return {
			slug: 'runtimes',
			title: `${params.id} · Runtimes · wasm.fyi`,
			description: `Benchmarks, feature conformance, and configuration details for ${params.id} on wasm.fyi.`
		};
	}
	const key = (routeId === '/' || !routeId ? 'home' : routeId.slice(1)) as keyof typeof OG_PAGES;
	const page = OG_PAGES[key] ?? OG_PAGES.home;
	return { slug: OG_PAGES[key] ? key : 'home', title: page.title, description: page.description };
}

/**
 * Head metadata the production host injects into the application shell, which
 * otherwise reaches crawlers without any page-specific tags. Paths have no
 * trailing slash; workload pages use the `{name}` templates.
 */
export function ogManifest() {
	const pages: Record<string, OgPage & { image: string }> = {};
	for (const slug of Object.keys(OG_PAGES) as (keyof typeof OG_PAGES)[]) {
		const route = slug === 'home' ? '/' : '/' + slug;
		const { title, description } = ogFor(route, {});
		pages[slug === 'home' ? '' : route] = { title, description, image: `/og/${slug}.png` };
	}
	for (const id of PROPOSAL_IDS) {
		const { title, description } = ogFor('/[proposal=proposal]', { proposal: id });
		pages['/' + id] = { title, description, image: `/og/${id}.png` };
	}
	return { origin: SITE_ORIGIN, width: OG_WIDTH, height: OG_HEIGHT, siteName: 'wasm.fyi', pages, workload: { title: OG_WORKLOAD.title, description: OG_WORKLOAD.description, image: '/og/workload.png' } };
}
