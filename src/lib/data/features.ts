// Feature catalog, core MVP test families, WASI interfaces, and proposal pages —
// driven directly from engines/features-catalog.json + src/lib/data/proposals.json.
import { liveArray } from '../api/live-array';
import { viewData } from '../view-data';
import type { CompatSection, FeatureRow, Proposal, ProposalId, SupportCode } from './types';
import proposalSnapshot from './proposals.json';
import featureCatalog from '../../../engines/features-catalog.json';

interface CatalogFeature {
	id: string;
	name: string;
	phase?: number | string;
	spec?: string | null;
	url?: string;
	webassembly_org_key?: string;
	page?: boolean;
	details?: {
		title: string;
		long: string;
		repo: string;
		ver: string;
		hist: [string, string][];
		tools: [string, SupportCode, string][];
	};
}

interface CatalogDoc {
	core_suites?: Array<{ id: string; name: string; phase: string; url?: string }>;
	groups: Array<{ id: string; name: string; features: CatalogFeature[] }>;
}

const catalog = featureCatalog as unknown as CatalogDoc;
const allCatalogFeatures: CatalogFeature[] = catalog.groups.flatMap((g) => g.features);

export const BROWSERS = ['Chrome', 'Firefox', 'Safari'];

const SYSTEM: FeatureRow[] = (catalog.groups.find((g) => g.id === 'system')?.features ?? [])
	.filter((f) => !f.webassembly_org_key)
	.map((f) => ({
		g: 'System interfaces',
		id: f.id,
		name: f.name,
		phase: f.spec || 'System interface',
		b: [],
		r: '',
		url: f.url
	}));

/** webassembly.org feature key → canonical feature ID and optional dedicated page, derived from features-catalog.json. */
const KNOWN: Record<string, { id: string; page?: ProposalId }> = Object.fromEntries(
	allCatalogFeatures
		.filter((f) => Boolean(f.webassembly_org_key))
		.map((f) => [f.webassembly_org_key!, { id: f.id, page: f.page ? f.id : undefined }])
);

/** Group order follows webassembly.org/features: phase 5 → 1, then inactive. */
export const PHASE_GROUPS = [
	[5, 'Phase 5 · Standardized'],
	[4, 'Phase 4 · Standardize the feature'],
	[3, 'Phase 3 · Implementation'],
	[2, 'Phase 2 · Proposed spec text'],
	[1, 'Phase 1 · Feature proposal'],
	['inactive', 'Inactive']
] as const;

const kebab = (key: string) => key.replace(/[A-Z]/g, (c) => '-' + c.toLowerCase());
export const PROPOSALS_RETRIEVED = proposalSnapshot.retrieved;

/** The features listed on webassembly.org/features, in its order. */
export const FEATS: FeatureRow[] = PHASE_GROUPS.flatMap(([phase, g]) =>
	proposalSnapshot.proposals
		.filter((p) => p.phase === phase)
		.map((p): FeatureRow => {
			const known = KNOWN[p.key];
			const label = phase === 'inactive' ? 'Inactive' : `Phase ${phase}` + (p.spec ? ` · Wasm ${p.spec}` : '');
			return { g, id: known?.id ?? kebab(p.key), name: p.name, phase: label, b: [], r: '', page: known?.page, url: p.url };
		})
);

/** Measured interface families outside the proposal list (WASI). */
export const CORPUS_FEATS: FeatureRow[] = [...SYSTEM];

/** Rows of the Features table: proposals by phase (Wasm 2.0, Wasm 3.0, active proposals), then WASI interfaces. */
export const FEATURE_ROWS: FeatureRow[] = [...FEATS, ...SYSTEM];

export const SUPC: Record<SupportCode, [string, string]> = {
	y: ['✓', 'yes'],
	f: ['⚐', 'flag'],
	p: ['~', 'partial'],
	n: ['✕', 'no'],
	'?': ['–', 'unknown'],
	'-': ['n/a', 'n/a']
};

/** Proposal landing pages derived directly from engines/features-catalog.json (`page: true`). */
export const CATALOG_PROPOSAL_IDS: ProposalId[] = allCatalogFeatures.filter((f) => f.page && f.details).map((f) => f.id);

export const PROPS: Record<ProposalId, Proposal> = Object.fromEntries(
	allCatalogFeatures.filter((f) => f.page && f.details).map((f) => [f.id, f.details!])
);

export const COMPAT: CompatSection[] = liveArray(() => {
	const sections: CompatSection[] = [
		{ sec: 'Feature and interface corpus', unit: 'tests', suite: 'Original MIT spec tests · independent exact oracles', fams: [] }
	];
	const families = [...new Set(viewData.catalogue.filter((w) => w.id.startsWith('features/')).map((w) => w.id.split('/')[1]))];
	for (const id of families) {
		const workloads = viewData.catalogue.filter((w) => w.id.startsWith('features/' + id + '/') && !w.baseline);
		const metadata = [...FEATS, ...CORPUS_FEATS].find((f) => f.id === id);
		sections[0].fams.push({
			id,
			name: metadata?.name || id,
			total: workloads.length,
			page: metadata?.page,
			kids: workloads.map((w) => [w.id, 1]),
			r: []
		});
	}
	return sections;
}, () => viewData.catalogue);

for (const f of [...FEATS, ...CORPUS_FEATS, ...FEATURE_ROWS]) {
	f.b = ['?', '?', '?'];
	f.r = '?????????';
}
export const FLAGS: Record<string, string> = {};
export const FT: Record<string, [string, string, string, string, string, string][]> = {};
