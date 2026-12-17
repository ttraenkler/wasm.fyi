// Shared runtime selection for the scope bar, its engine tray and the filter panel: why a runtime
// is in or out, and how to bring one back by lifting only the constraints that exclude it.
import { ui } from './state.svelte';
import { featureSupport } from './feature-support.svelte';
import { CFG, execOf, langOf, type Exec } from './data/runtimes';
import type { CfgId } from './data/types';
import { emptyRuntimeFilters, nameMatcher } from './runtime-filters';

export type Why = { kind: 'shown' | 'manual' | 'exec' | 'lang' | 'spec' | 'feature' | 'pass' | 'conf' | 'name' | 'rank'; text: string };

export const passOf = (id: string) => ui.filterRows.find((r) => r.id === id)?.values.pass ?? null;
export const confOf = (id: string) => ui.filterRows.find((r) => r.id === id)?.values.conf ?? null;

/** Why each runtime is in or out, naming the first constraint that removes it. */
export function exclusions(ids: readonly CfgId[]): Map<CfgId, Why> {
	const matches = nameMatcher(ui.runtimeFilters.name);
	const rows = new Map(ui.filterRows.map((r) => [r.id, r]));
	const out = new Map<CfgId, Why>();
	for (const id of ids) {
		const c = CFG.find((x) => x.id === id);
		if (!c) continue;
		const pass = rows.get(id)?.values.pass ?? null;
		const conf = rows.get(id)?.values.conf ?? null;
		let w: Why;
		if (ui.exec !== 'all' && execOf(c) !== ui.exec) w = { kind: 'exec', text: execOf(c) };
		else if (ui.lang !== 'all' && langOf(c) !== ui.lang) w = { kind: 'lang', text: langOf(c) };
		else if (ui.wasmSpec && ui.wasmSpec !== 'all' && !featureSupport.supportsSpec(c, ui.wasmSpec)) {
			const miss = featureSupport.missingSpecFeatures(c, ui.wasmSpec);
			const detail = miss.length ? ` — missing ${miss.slice(0, 3).join(', ')}${miss.length > 3 ? ` +${miss.length - 3}` : ''}` : '';
			w = { kind: 'spec', text: `no Wasm ${ui.wasmSpec}${detail}` };
		} else if (ui.reqFeatures?.length && featureSupport.missingFeatures(c, ui.reqFeatures).length) {
			const miss = featureSupport.missingFeatures(c, ui.reqFeatures).map((fid) => featureSupport.featureName(fid));
			w = { kind: 'feature', text: `missing ${miss.slice(0, 2).join(', ')}${miss.length > 2 ? ` +${miss.length - 2}` : ''}` };
		}
		else if (ui.hide[id]) w = { kind: 'manual', text: 'hidden' };
		else if (!ui.scope.hide[id]) w = { kind: 'shown', text: '' };
		else if (pass != null && pass < ui.passRate) w = { kind: 'pass', text: `below ${ui.passRate}%` };
		else if (conf != null && conf < ui.minConfidence) w = { kind: 'conf', text: `confidence ${Math.round(conf)}% < ${ui.minConfidence}%` };
		else if (!matches(rows.get(id)?.name ?? c.rt)) w = { kind: 'name', text: 'name' };
		else w = { kind: 'rank', text: 'outside ranking' };
		out.set(id, w);
	}
	return out;
}

/** Show one runtime by lifting only the constraints that exclude it. */
export function includeRuntime(id: CfgId) {
	const c = CFG.find((x) => x.id === id);
	if (!c) return;
	const w = exclusions([id]).get(id);
	const nextHide: Partial<Record<CfgId, boolean>> = { ...ui.hide };
	if (ui.exec !== 'all' && execOf(c) !== ui.exec) {
		const prevExec = ui.exec;
		for (const x of CFG) {
			if (x.id !== id && execOf(x) !== prevExec) nextHide[x.id] = true;
		}
		ui.exec = 'all';
	}
	if (ui.lang !== 'all' && langOf(c) !== ui.lang) ui.lang = 'all';
	if (ui.wasmSpec && ui.wasmSpec !== 'all' && !featureSupport.supportsSpec(c, ui.wasmSpec)) ui.wasmSpec = 'all';
	if (ui.reqFeatures?.length) {
		const missing = new Set(featureSupport.missingFeatures(c, ui.reqFeatures));
		if (missing.size) ui.reqFeatures = ui.reqFeatures.filter((f) => !missing.has(f));
	}
	const pass = passOf(id);
	if (pass != null && pass < ui.passRate) ui.passRate = Math.floor(pass);
	const conf = confOf(id);
	if (conf != null && conf < ui.minConfidence) ui.minConfidence = Math.floor(conf);
	if (w?.kind === 'name' || w?.kind === 'rank') ui.runtimeFilters = emptyRuntimeFilters();
	nextHide[id] = false;
	ui.hide = nextHide;
}

/** Switch execution-model filter and reset manual per-runtime hides so the filter is exact. */
export function selectExec(exec: Exec) {
	ui.exec = exec;
	ui.hide = {};
}

export function toggleRuntime(id: CfgId) {
	if (!ui.scope.hide[id]) ui.hide = { ...ui.hide, [id]: true };
	else includeRuntime(id);
}

export function soloRuntime(id: CfgId) {
	includeRuntime(id);
	ui.hide = Object.fromEntries(CFG.map((x) => [x.id, x.id !== id]));
}

export function resetScope() {
	ui.runtimeFilters = emptyRuntimeFilters();
	ui.exec = 'all';
	ui.lang = 'all';
	ui.corpusScope = 'all';
	ui.wasmSpec = 'all';
	ui.reqFeatures = [];
	ui.passRate = 0;
	ui.minConfidence = 0;
	ui.hide = {};
}
