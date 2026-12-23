// Measured configurations and hosts use pinned report identities. Runtime metadata
// is loaded dynamically from engines/*/{engine.json,features.json} (and refreshed from live /api/summary).
import { shortVersion, versionIdentity } from '../version-identity';
import { datasetView } from '../api/view.svelte';
import { engineOrder } from '../engine-order.svelte';
import { viewData } from '../view-data';
import {
	adapterColor,
	adapterPlatformBucket,
	adapterToRuntime,
	allAdapters,
	getAdapter,
	mergeAdapterManifests,
	type AdapterManifest
} from './adapters';
import type { Cfg, CfgId, Machine, MachineId, Runtime } from './types';

export const runtimeRegistry: Runtime[] = allAdapters().map(adapterToRuntime);

const runtimes: Runtime[] = [...runtimeRegistry];
const runtimesById: Record<string, Runtime> = Object.fromEntries(runtimes.map((r) => [r.id, r]));

function ensureRuntime(rtId: string): Runtime {
	let runtime = runtimesById[rtId];
	if (runtime) return runtime;
	const existing = runtimeRegistry.find((r) => r.id === rtId);
	if (existing) {
		runtimes.push(existing);
		runtimesById[rtId] = existing;
		return existing;
	}
	const ad = getAdapter(rtId);
	runtime = ad
		? adapterToRuntime(ad)
		: {
				id: rtId,
				name: rtId,
				lang: 'Other',
				exec: ['Compiler'],
				tiers: 'WebAssembly runtime',
				arch: ['AMD64', 'ARM64'],
				wasi: 'not measured',
				cm: '?',
				repo: '',
				lic: 'not reviewed',
				rel: 'not collected',
				size: 'not measured',
				embed: [],
				notes: []
			};
	runtimeRegistry.push(runtime);
	runtimes.push(runtime);
	runtimesById[rtId] = runtime;
	return runtime;
}

/** Merge live adapter manifests received from the server into runtimeRegistry/RTS/RTB. */
export function syncRuntimeRegistry(manifests: readonly AdapterManifest[]): AdapterManifest[] {
	const added = mergeAdapterManifests(manifests);
	for (const raw of manifests) {
		if (!raw?.id) continue;
		const ad = getAdapter(raw.id);
		if (!ad) continue;
		const updated = adapterToRuntime(ad);
		const idx = runtimeRegistry.findIndex((r) => r.id === ad.id);
		if (idx >= 0) {
			Object.assign(runtimeRegistry[idx], updated);
			if (!runtimesById[ad.id]) {
				runtimes.push(runtimeRegistry[idx]);
				runtimesById[ad.id] = runtimeRegistry[idx];
			}
		} else {
			runtimeRegistry.push(updated);
			runtimes.push(updated);
			runtimesById[ad.id] = updated;
		}
	}
	return added;
}

export const RTS: readonly Runtime[] = runtimes;
export const RTB: Readonly<Record<string, Runtime>> = runtimesById;
export const SA: readonly string[] = allAdapters().map((a) => a.id);

const applicationCFG: Cfg[] = [
	{ id: 'A', rt: 'wasmtime', ver: 'not collected', be: 'cranelift', kind: 'optimizing JIT', col: adapterColor('wasmtime'), hollow: false },
	{ id: 'D', rt: 'wasmer', ver: 'not collected', be: 'singlepass-jit', kind: 'single-pass JIT', col: adapterColor('wasmer'), hollow: true, pattern: 'hollow' },
	{ id: 'E', rt: 'wazero', ver: 'not collected', be: 'compiler', kind: 'Wazevo compiler', col: adapterColor('wazero'), hollow: false },
	{ id: 'F', rt: 'v8', ver: 'not collected', be: 'turboshaft', kind: 'optimizing JIT', col: adapterColor('v8'), hollow: false },
	{ id: 'G', rt: 'wago', ver: 'not collected', be: 'go', kind: 'compiler', col: adapterColor('wago'), hollow: false, interp: false }
];

// The per-workload Benchmarks matrix includes each measured engine configuration.
// Aggregate leaderboards still use viewData.applicationConfigurations only.
const additionalCFG: Cfg[] = [
	{ id: 'L', rt: 'wavm', be: 'llvm-jit', ver: 'not collected', kind: 'optimizing JIT', col: adapterColor('wavm'), hollow: false }
];
const aotCFG: Cfg[] = [
	{ id: 'T', rt: 'wasm2c', be: 'gcc', ver: 'not collected', kind: 'C AOT · gcc', col: adapterColor('wasm2c'), hollow: false },
	{ id: 'U', rt: 'w2c2', be: 'gcc', ver: 'not collected', kind: 'C AOT · gcc', col: adapterColor('w2c2'), hollow: false }
];
const configurations: Cfg[] = [...applicationCFG, ...additionalCFG, ...aotCFG];

// Iterates in the reader's engine order when one is set; otherwise the array itself.
let orderedCache: { ids: readonly string[]; length: number; generation: number; view: Cfg[] } | undefined;
function orderedConfigurations(): Cfg[] {
	const base = configurations.filter((c) => c.rt !== 'wago');
	const ids = engineOrder.ids;
	if (!ids.length) return base;
	const generation = datasetView.generation;
	if (orderedCache && orderedCache.ids === ids && orderedCache.length === base.length && orderedCache.generation === generation) {
		return orderedCache.view;
	}
	const rank = new Map(ids.map((id, i) => [id, i]));
	const view = base
		.map((c, i) => ({ c, i }))
		.sort((a, b) => (rank.get(a.c.id) ?? ids.length + a.i) - (rank.get(b.c.id) ?? ids.length + b.i))
		.map((x) => x.c);
	orderedCache = { ids, length: base.length, generation, view };
	return view;
}

export const CFG: readonly Cfg[] = new Proxy(configurations, {
	get: (_target, key) => {
		datasetView.generation;
		const target = orderedConfigurations();
		const value = Reflect.get(target, key);
		return typeof value === 'function' ? value.bind(target) : value;
	}
});
export const FEATURE_CFG = CFG;

/** Alphanumeric order with letters before digits, so wasm2go follows wasmtime and w2c2 follows wizard. */
const alnum = (a: string, b: string) => {
	const key = (s: string) => [...s.toLowerCase()].map((ch) => (/[0-9]/.test(ch) ? '{' + ch : ch)).join('');
	const x = key(a),
		y = key(b);
	return x < y ? -1 : x > y ? 1 : 0;
};

/** Keeps every engine list on the site in alphanumeric order: runtime name, then backend. */
export function sortCFG() {
	configurations.sort((a, b) => alnum(a.rt, b.rt) || alnum(a.label || a.be || '', b.label || b.be || '') || a.id.localeCompare(b.id));
}
sortCFG();

export const FEATURE_ENGINES: readonly string[] = new Proxy([] as string[], {
	get: (_target, key) => {
		const ids = runtimeRegistry.map((r) => r.id);
		const value = Reflect.get(ids, key);
		return typeof value === 'function' ? value.bind(ids) : value;
	}
});

for (const c of FEATURE_CFG) {
	const measured = viewData.hosts.m1.configurations[c.id] || viewData.hosts.m2.configurations[c.id];
	const released = [...viewData.featureVersions.m1, ...viewData.featureVersions.m2].find(
		(v) => v.id === viewData.configurations[c.id] && v.channel === 'stable' && v.description.runtime_version === measured?.version
	);
	if (measured && (released || !/^[a-f0-9]{40}(?:\/|$)|nightly|snapshot|canary|0\.0\.0-prerelease/i.test(measured.version))) {
		c.ver = shortVersion(released?.version || measured.version);
		c.be = ['wasm2c', 'w2c2'].includes(c.rt) ? 'gcc' : c.id === 'R' ? measured.backend + ' + async' : measured.backend;
	}
	if (c.id === 'E' || c.id === 'G') {
		c.interp = false;
		c.kind = 'JIT compiler';
	}
}
for (const runtime of RTS) {
	const c = FEATURE_CFG.find((c) => c.rt === runtime.id);
	if (c) {
		runtime.rel = c.ver;
		runtime.size = 'not measured';
	} else {
		runtime.rel = 'not collected';
		runtime.size = 'not measured';
	}
}

export const WF: Record<CfgId, number> = { A: 1, B: 1, C: 1, D: 1, E: 1, F: 1, G: 1, H: 1, I: 1, J: 1, K: 1, L: 1, M: 1, N: 1, O: 1, P: 1, Q: 1, R: 1, S: 1, T: 1, U: 1 };
export const MACH: Record<MachineId, Machine> = new Proxy({} as Record<MachineId, Machine>, {
	get: (_, id) => {
		const h = viewData.hosts[id as MachineId];
		return h
			? {
					l: h.label,
					os: h.os,
					f: {},
					off: Object.fromEntries(FEATURE_CFG.filter((c) => !h.configurations[c.id]).map((c) => [c.id, 'Configuration not collected on this host']))
				}
			: undefined;
	},
	ownKeys: () => Object.keys(viewData.hosts),
	getOwnPropertyDescriptor: () => ({ enumerable: true, configurable: true })
});

const configurationsById = Object.fromEntries(configurations.map((c) => [c.id, c])) as Record<CfgId, Cfg>;
export const CB: Readonly<Record<CfgId, Cfg>> = configurationsById;

/** Register once: tables, cards and runtime metadata share the same configuration. */
export function registerConfiguration(cfg: Cfg): Cfg {
	const previous = configurationsById[cfg.id];
	if (previous) return previous;
	ensureRuntime(cfg.rt);
	configurations.push(cfg);
	configurationsById[cfg.id] = cfg;
	sortCFG();
	return cfg;
}

export function configVersion(machine: MachineId, id: CfgId) {
	const version = viewData.hosts[machine].configurations[id]?.version;
	return version ? shortVersion(version) : 'not collected';
}

for (const c of CFG) {
	const displayBackend = c.be;
	c.label ??= displayBackend;
	Object.defineProperty(c, 'ver', {
		enumerable: true,
		configurable: true,
		get: () => shortVersion((viewData.hosts.m1.configurations[c.id] || viewData.hosts.m2.configurations[c.id] || viewData.hosts.m3.configurations[c.id])?.version || 'not collected')
	});
	Object.defineProperty(c, 'be', {
		enumerable: true,
		configurable: true,
		get: () => {
			const backend = (viewData.hosts.m1.configurations[c.id] || viewData.hosts.m2.configurations[c.id] || viewData.hosts.m3.configurations[c.id])?.backend;
			return ['wasm2c', 'w2c2'].includes(c.rt) ? 'gcc' : backend || displayBackend;
		}
	});
}

export function configIdentity(machine: MachineId, id: CfgId) {
	const c = viewData.hosts[machine].configurations[id];
	return c ? versionIdentity(c.version, c.source) : { label: 'not collected', url: null };
}

/** Execution model for the scope filter. Backend metadata decides; falls back to interpreter-only runtimes. */
export type Exec = 'all' | 'compiler' | 'interpreter';
export const execOf = (c: Cfg): Exclude<Exec, 'all'> => {
	const be = c.label || c.be || '';
	return c.interp || /interp/i.test(be) || (!be && runtimeRegistry.find((r) => r.id === c.rt)?.exec.join() === 'Interpreter')
		? 'interpreter'
		: 'compiler';
};

/**
 * Backends that defer codegen or bytecode translation out of module load (`compile`)
 * into `first` call. They are still shown in the Module load column (badged `lazy`)
 * and compete fairly in Cold start (`load + instantiate + first`), but are excluded
 * from eager compilation leaderboards.
 */
const LAZY_COMPILE_BACKENDS = new Set([
	'v8:default',
	'jsc:default',
	'jsc:omg',
	'libwasm:jit',
	'zwasm:jit',
	'wasm3:interpreter',
	'graalwasm:truffle-jit'
]);

export const isLazyCompile = (c: Pick<Cfg, 'rt' | 'be' | 'label'>): boolean => {
	const be = (c.be || c.label || '').toLowerCase();
	return LAZY_COMPILE_BACKENDS.has(`${c.rt.toLowerCase()}:${be}`);
};

export const LAZY_COMPILE_NOTE =
	'Lazy compilation: this backend only parses/validates during module load and defers codegen to first call. Compare Cold start for an apples-to-apples startup measurement.';

/** Implementation language of a runtime, derived from adapter.json. C and C++ form one group. */
export const langOf = (c: Pick<Cfg, 'rt'>): string => {
	const lang = getAdapter(c.rt)?.language ?? runtimeRegistry.find((r) => r.id === c.rt)?.lang ?? 'Other';
	return /^C(\+\+)?(\s*\/\s*C(\+\+)?)?$/.test(lang.replace(/\s+/g, '')) ? 'C/C++' : lang;
};

/** Ecosystem/platform bucket of a runtime, derived from adapter.json. */
export const PLATFORM_ORDER = ['JS', 'Systems', 'Go', 'JVM'] as const;
export const platformOf = (c: Pick<Cfg, 'rt'>): string => adapterPlatformBucket(c.rt);
