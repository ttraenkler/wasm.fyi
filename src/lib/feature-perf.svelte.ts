/** Shared reactive loader for /api/feature-perf, used by FeatureLeaders and FeaturePerfMatrix. */
import { getAdapter, hideWagoInUI } from '$lib/data/adapters';
import { FEATURE_CFG } from '$lib/data/runtimes';
import type { Cfg } from '$lib/data/types';

export interface FeaturePerfWorkloadMeta {
	id: string;
	name: string;
	kind: string;
	description?: string;
	bytes: number;
}
export interface FeaturePerfGroup {
	id: string;
	name: string;
	spec: string;
	workloads: FeaturePerfWorkloadMeta[];
}
export interface FeaturePerfWorkloadCell {
	status: string;
	steady_ms?: number;
	compile_ms?: number;
}
export interface FeaturePerfSummaryCell {
	passed: number;
	total: number;
	steady_ms?: number;
	workloads: Record<string, FeaturePerfWorkloadCell>;
}
export interface FeaturePerfEngineRow {
	id: string;
	engine: string;
	backend: string;
	version: string;
	passed: number;
	total: number;
	features: Record<string, FeaturePerfSummaryCell>;
}
export interface FeaturePerfPayload {
	machine: string;
	features: FeaturePerfGroup[];
	engines: FeaturePerfEngineRow[];
}

export const MACHINE_TO_PLATFORM: Record<string, string> = {
	m1: 'darwin-arm64',
	m2: 'linux-amd64-5950x',
	m3: 'linux-amd64-5950x'
};

class FeaturePerfStore {
	payload = $state<FeaturePerfPayload | null>(null);
	loading = $state(false);
	private loadedPlatform = '';
	private inflight: Promise<void> | null = null;

	async ensure(machine: string) {
		const platform = MACHINE_TO_PLATFORM[machine] || 'darwin-arm64';
		if (platform === this.loadedPlatform && this.payload) return;
		if (this.inflight && platform === this.loadedPlatform) return this.inflight;
		this.loadedPlatform = platform;
		this.loading = true;
		this.inflight = (async () => {
			try {
				const res = await fetch(`/api/feature-perf?platform=${encodeURIComponent(platform)}`);
				if (res.ok) {
					this.payload = (await res.json()) as FeaturePerfPayload;
				}
			} catch {
				// Static preview without live API.
			} finally {
				this.loading = false;
				this.inflight = null;
			}
		})();
		return this.inflight;
	}
}

export const featurePerf = new FeaturePerfStore();

export function matchFeaturePerfEngine(payload: FeaturePerfPayload, c: Cfg): FeaturePerfEngineRow | null {
	const be = (c.be || c.label || '').toLowerCase();
	const rt = c.rt.toLowerCase();
	for (const e of payload.engines) {
		const eb = e.backend.toLowerCase();
		const er = e.engine.toLowerCase();
		if (er === rt && (eb === be || (eb === 'cc' && be === 'gcc') || (eb === 'railshot' && be === 'go'))) return e;
		if (e.id.toLowerCase() === `${rt}-${be}`) return e;
	}
	return null;
}

export function visibleFeaturePerfEngines(payload: FeaturePerfPayload | null, hide: Partial<Record<string, boolean>>) {
	if (!payload) return [];
	const out: { cfg: Cfg; row: FeaturePerfEngineRow }[] = [];
	const used = new Set<string>();
	for (const c of FEATURE_CFG) {
		if (hide[c.id]) continue;
		if ((c.rt === 'wago' && hideWagoInUI()) || getAdapter(c.rt)?.enabled === false) continue;
		const row = matchFeaturePerfEngine(payload, c);
		if (!row || row.passed <= 0 || used.has(row.id)) continue;
		used.add(row.id);
		out.push({ cfg: c, row });
	}
	return out;
}
