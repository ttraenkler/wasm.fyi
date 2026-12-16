import { describe, it, expect, vi } from 'vitest';
import { render } from 'svelte/server';
const { ui, configs } = vi.hoisted(() => ({
	ui: {
		compatView: 'support',
		perfMetric: 'exec',
		scope: { machine: 'm1', average: 'geo' as 'geo' | 'mean', cohortMode: 'per-engine', hide: {} }
	},
	configs: ['G', 'H', 'I', 'J', 'K', 'L'].map((id, k) => ({
		id,
		rt: 'runtime' + k,
		be: 'compiler',
		col: '#888',
		hollow: false
	}))
}));
vi.mock('./view-data', () => ({ viewData: {}, viewCell: () => ({ st: 'ok', v: 1 }) }));
vi.mock('./state.svelte', () => ({ ui }));
vi.mock('./data/features', () => ({
	FEATURE_ROWS: [{ id: 'a' }, { id: 'b' }, { id: 'c' }],
	COMPAT: [{ fams: [{ id: 'a' }, { id: 'b' }, { id: 'c' }] }]
}));
vi.mock('./data/runtimes', () => ({
	FEATURE_CFG: configs,
	CB: Object.fromEntries(configs.map((c) => [c.id, c]))
}));
vi.mock('./model', () => ({ featureContracts: () => [{}] }));
vi.mock('./support', () => ({
	engineFeatureVersions: (_rt: string, _s: unknown, channel: string, id: string) =>
		channel === (['G', 'H'].includes(id) ? 'stable' : 'development') ? ['snapshot'] : [],
	runtimeFeatureTrack: (rt: string) => ({ expected: 6, pass: Number(rt.slice(-1)) + 1 })
}));
vi.mock('./api/controller.svelte', () => ({ apiView: { ready: true } }));
vi.mock('./tip', () => ({ tipCard: () => '' }));
import FeatureLeaders from './components/FeatureLeaders.svelte';

describe('feature leader cards (testing only)', () => {
	it('ranks latest snapshots by broadest support and spec test pass rate', () => {
		const html = render(FeatureLeaders, { props: { cols: configs.map((c) => c.id) as never[] } }).body;
		expect(html).toContain('Broadest support');
		expect(html).toContain('Spec test pass rate');
		expect(html).toContain('runtime5');
		expect(html).toContain('runtime4');
		expect(html).toContain('100.0%');
	});

	it('does not render feature performance cards', () => {
		const html = render(FeatureLeaders, { props: { cols: configs.map((c) => c.id) as never[] } }).body;
		expect(html).not.toContain('Fastest feature compilation');
		expect(html).not.toContain('Fastest feature execution');
	});
});
