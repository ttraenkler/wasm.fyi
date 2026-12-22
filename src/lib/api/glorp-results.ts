export const GLORP_TIERS = ['1.0', '2.0', '3.0'] as const;
export const GLORP_TRACKER = 'https://github.com/wasm-fyi/tracker';
export const GLORP_FEED = 'https://raw.githubusercontent.com/wasm-fyi/tracker/glorp-results/latest.json';

type Tier = (typeof GLORP_TIERS)[number];
type Outcomes = Record<string, number>;

export interface GlorpResult {
	target: string;
	runtime: string;
	platform: string;
	runtime_version?: string;
	status: string;
	tiers: Record<Tier, Outcomes>;
}

export interface GlorpSnapshot {
	run_id: string;
	run_attempt: string;
	corpus_revision: string;
	generated_at: string;
	corpus_count: number;
	results: GlorpResult[];
}

function record(value: unknown): value is Record<string, unknown> {
	return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function matches(value: unknown, pattern: RegExp): value is string {
	return typeof value === 'string' && pattern.test(value);
}

function count(value: unknown): value is number {
	return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

export function parseGlorpSnapshot(value: unknown): GlorpSnapshot {
	const invalid = () => new Error('Invalid Glorp snapshot');
	if (!record(value) || value.schema !== 1 || value.suite !== 'glorp' || value.scope !== 'full' ||
		!count(value.corpus_count) || !value.corpus_count || value.selected_count !== value.corpus_count ||
		!matches(value.corpus_revision, /^[a-f0-9]{40}$/) ||
		!matches(value.run_id, /^\d+$/) || !matches(value.run_attempt, /^[1-9]\d*$/) ||
		typeof value.generated_at !== 'string' || !Number.isFinite(Date.parse(value.generated_at)) ||
		!Array.isArray(value.results) || !value.results.length) throw invalid();

	const size = value.corpus_count;
	const seen = new Set<string>();
	let tierSizes: number[] | undefined;
	const results = value.results.map((row: unknown): GlorpResult => {
		const slug = /^[a-z0-9][a-z0-9._+-]*$/;
		if (!record(row) || !matches(row.target, slug) || !matches(row.runtime, slug) ||
			!row.target.startsWith(row.runtime + '-') ||
			!matches(row.platform, /^[a-z0-9]+\/[a-z0-9]+$/) ||
			!matches(row.status, slug) || !record(row.tiers)) throw invalid();

		const key = row.target + ':' + row.platform;
		if (seen.has(key)) throw invalid();
		seen.add(key);
		const entries = GLORP_TIERS.map((tier) => {
			const outcomes = (row.tiers as Record<string, unknown>)[tier];
			if (!record(outcomes) || !count(outcomes['not-run'])) throw invalid();
			const counters: Outcomes = {};
			for (const [outcome, n] of Object.entries(outcomes)) {
				if (!/^[a-z][a-z0-9-]*$/.test(outcome) || !count(n)) throw invalid();
				counters[outcome] = n;
			}
			return [tier, counters] as const;
		});
		const sizes = entries.map(([, outcomes]) => Object.values(outcomes).reduce((total, n) => total + n, 0));
		if (sizes.reduce((total, n) => total + n, 0) !== size ||
			sizes.some((n, index) => tierSizes && n !== tierSizes[index])) throw invalid();
		tierSizes ??= sizes;
		return {
			target: row.target, runtime: row.runtime, platform: row.platform, status: row.status,
			runtime_version: typeof row.runtime_version === 'string' ? row.runtime_version : undefined,
			tiers: Object.fromEntries(entries) as GlorpResult['tiers']
		};
	});
	return {
		run_id: value.run_id, run_attempt: value.run_attempt, corpus_revision: value.corpus_revision,
		generated_at: value.generated_at, corpus_count: size, results
	};
}

export const glorpRunLink = (snapshot: GlorpSnapshot) =>
	`${GLORP_TRACKER}/actions/runs/${snapshot.run_id}/attempts/${snapshot.run_attempt}`;

export function glorpPlatforms(rows: readonly GlorpResult[]): string[] {
	return [...new Set(rows.map((row) => row.platform))].sort((a, b) =>
		a === 'linux/amd64' ? -1 : b === 'linux/amd64' ? 1 : a.localeCompare(b));
}

export function glorpScore(outcomes: Outcomes) {
	const passed = outcomes.pass ?? 0;
	const unrun = outcomes['not-run'] ?? 0;
	const attempted = Object.values(outcomes).reduce((total, n) => total + n, 0) - unrun;
	const percent = attempted ? passed / attempted * 100 : null;
	const rounded = percent !== null ? Number(percent.toFixed(2)) : null;
	const label = rounded === null ? '—' :
		rounded === 100 && passed !== attempted ? '>99.99%' :
		rounded === 0 && passed > 0 ? '<0.01%' : `${rounded}%`;
	return { passed, unrun, attempted, label };
}
