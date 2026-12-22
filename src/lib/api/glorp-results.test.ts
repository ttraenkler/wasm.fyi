import { describe, expect, it } from 'vitest';
import { glorpPlatforms, glorpRunLink, glorpScore, parseGlorpSnapshot } from './glorp-results';

const row = {
	target: 'v8-default', runtime: 'v8', runtime_version: '16.2.70', platform: 'linux/amd64',
	status: 'reported', tiers: {
		'1.0': { pass: 4260, 'not-run': 0 },
		'2.0': { pass: 4409, 'not-run': 0 },
		'3.0': { pass: 4364, timeout: 1, 'not-run': 0 }
	}
};
const feed = {
	schema: 1, suite: 'glorp', scope: 'full', corpus_count: 13034, selected_count: 13034,
	corpus_revision: '60f369ec5b7ddd79ecbad2a0b0f9ae63bd22911b',
	run_id: '50966994399', run_attempt: '1', generated_at: '2026-12-22T04:47:40+00:00',
	results: [row]
};

describe('Glorp scores', () => {
	it('counts timeouts and rejections as attempted, with unrun shown separately', () => {
		expect(glorpScore({ pass: 4, timeout: 1, unsupported: 3, 'not-run': 2 }))
			.toEqual({ passed: 4, unrun: 2, attempted: 8, label: '50%' });
	});
	it('distinguishes unrun and rejected-only tiers', () => {
		expect(glorpScore({ 'not-run': 100 }).label).toBe('—');
		expect(glorpScore({ 'compile-failure': 100, 'not-run': 0 }).label).toBe('0%');
	});
	it('does not round away a failed workload', () => {
		expect(glorpScore(row.tiers['3.0']).label).toBe('99.98%');
		expect(glorpScore({ pass: 99999, trap: 1 }).label).toBe('>99.99%');
		expect(glorpScore({ pass: 100000 }).label).toBe('100%');
	});
});

describe('Glorp snapshots', () => {
	it('retains separate backend and platform results and links to the exact run attempt', () => {
		const snapshot = parseGlorpSnapshot({ ...feed, results: [
			row, { ...row, target: 'v8-liftoff' }, { ...row, platform: 'linux/arm64' }
		] });
		expect(snapshot.results.map((result) => result.target)).toEqual(['v8-default', 'v8-liftoff', 'v8-default']);
		expect(glorpPlatforms(snapshot.results)).toEqual(['linux/amd64', 'linux/arm64']);
		expect(glorpRunLink(snapshot)).toContain('/runs/50966994399/attempts/1');
	});
	it('rejects smoke runs, inconsistent totals, and duplicate target/platform rows', () => {
		expect(() => parseGlorpSnapshot({ ...feed, scope: 'smoke' })).toThrow();
		expect(() => parseGlorpSnapshot({ ...feed, corpus_count: 999 })).toThrow();
		expect(() => parseGlorpSnapshot({ ...feed, results: [row, row] })).toThrow();
		expect(() => parseGlorpSnapshot({ ...feed, results: [row, {
			...row, target: 'v8-liftoff',
			tiers: { ...row.tiers, '1.0': { pass: 4261, 'not-run': 0 }, '2.0': { pass: 4408, 'not-run': 0 } }
		}] })).toThrow();
	});
});
