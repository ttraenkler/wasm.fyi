import type { MarkerPattern, Runtime, SupportCode } from './types';

export interface AdapterBackendManifest {
	id: string;
	name: string;
	kind?: string;
	default?: boolean;
	args?: string[];
	description?: string;
}

export type DeclaredFeatureStatus =
	| 'default'
	| 'flag'
	| 'plugin'
	| 'partial'
	| 'in-progress'
	| 'unsupported'
	| 'not-planned'
	| 'na';

export interface AdapterFeatureManifest {
	status: DeclaredFeatureStatus | string;
	flag?: string;
	plugin?: string;
	tracking?: string;
	since?: string;
	note?: string;
}

export type EngineEcosystem = 'JS' | 'Go' | 'JVM' | 'Systems';
export type BindingEcosystem = EngineEcosystem | 'Python' | '.NET';

export interface AdapterBindingManifest {
	ecosystem: BindingEcosystem;
	name: string;
	mechanism?: string;
	url?: string;
}

export interface AdapterManifest {
	schema?: number;
	id: string;
	name: string;
	webassembly_org_name?: string;
	ecosystem?: EngineEcosystem;
	enabled?: boolean;
	language?: string;
	license?: string;
	repository?: string;
	website?: string;
	color?: string;
	platforms?: string[];
	backends?: AdapterBackendManifest[];
	bindings?: AdapterBindingManifest[];
	notes?: string[];
	features?: Record<string, AdapterFeatureManifest>;
}

interface EngineFeaturesDoc {
	schema?: number;
	engine?: string;
	features?: Record<string, AdapterFeatureManifest>;
}

const rawEngineManifests = import.meta.glob<AdapterManifest>('../../../engines/*/engine.json', {
	eager: true,
	import: 'default'
});

const rawEngineFeatures = import.meta.glob<EngineFeaturesDoc>('../../../engines/*/features.json', {
	eager: true,
	import: 'default'
});

/** CSS variable colors defined in app.css for theme-aware light/dark parity. */
const CSS_VAR_COLORS: Record<string, string> = {
	wasmtime: 'var(--rt-wasmtime)',
	wasmer: 'var(--rt-wasmer)',
	wazero: 'var(--rt-wazero)',
	v8: 'var(--rt-v8)',
	wago: 'var(--rt-wago)',
	wavm: 'var(--rt-wavm)',
	wasm2c: 'var(--rt-wasm2c)',
	w2c2: 'var(--rt-w2c2)'
};

/**
 * Legacy UI engine IDs emitted by compat_api.go mapEngineToUI for historical
 * compatibility. Any new adapter automatically uses `<adapter.id>-<backend.id>`.
 */
const CANONICAL_TO_UI: Record<string, string> = {
	'wasmtime-cranelift': 'wasmtime',
	'wazero-compiler': 'wazero',
	'wago-railshot': 'wago-go',
	'v8-turbofan': 'v8',
	'v8-default': 'v8',
	'wasmi-interpreter': 'wasmi',
	'wasm3-interpreter': 'wasm3',
	'jsc-default': 'jsc',
	'jsc-omg': 'jsc',
	'spidermonkey-default': 'spidermonkey',
	'spidermonkey-ion': 'spidermonkey',
	'wasm2c-cc': 'wasm2c-gcc',
	'wasm2c-gcc': 'wasm2c-gcc',
	'wasm2c-clang': 'wasm2c-gcc',
	'w2c2-cc': 'w2c2-gcc',
	'w2c2-gcc': 'w2c2-gcc',
	'w2c2-clang': 'w2c2-gcc',
	'wasm2go-go': 'wasm2go',
	'wavm-llvm-jit': 'wavm',
	'wamr-interpreter': 'wamr',
	'wasmedge-interpreter': 'wasmedge',
	'chicory-interpreter': 'chicory',
	'chicory-compiler': 'chicory-jit',
	'graalwasm-truffle-jit': 'graalwasm',
	'chasm-interpreter': 'chasm',
	'submilli-interpreter': 'submilli',
	'wazy-compiler': 'wazy',
	'libwasm-interpreter': 'libwasm'
};

/** Legacy/historical engine IDs that may appear in older snapshots or test fixtures. */
const LEGACY_BACKEND_OVERRIDES: Record<string, { rt: string; backend: string; interp?: boolean; pattern?: MarkerPattern }> = {
	wago: { rt: 'wago', backend: 'go', interp: false, pattern: 'solid' },
	'wago-go': { rt: 'wago', backend: 'go', interp: false, pattern: 'solid' },
	'wago-tinygo': { rt: 'wago', backend: 'tinygo', interp: false, pattern: 'hollow' },
	'wago-main': { rt: 'wago', backend: 'go', interp: false, pattern: 'solid' },
	'wago-beta.11': { rt: 'wago', backend: 'go', interp: false, pattern: 'hollow' },
	'wago-beta.12': { rt: 'wago', backend: 'go', interp: false, pattern: 'solid' },
	'v8-default': { rt: 'v8', backend: 'default', interp: false, pattern: 'diagonal' },
	'jsc-default': { rt: 'jsc', backend: 'default', interp: false, pattern: 'hollow' },
	'spidermonkey-default': { rt: 'spidermonkey', backend: 'default', interp: false, pattern: 'hollow' },
	'wamr-llvm-jit': { rt: 'wamr', backend: 'llvm-jit', interp: false, pattern: 'diagonal' },
	'wasmedge-jit': { rt: 'wasmedge', backend: 'jit', interp: false, pattern: 'hollow' },
	'wizard-v3-int': { rt: 'wizard', backend: 'v3-interpreter', interp: true, pattern: 'diagonal' },
	'zwasm-aot': { rt: 'zwasm', backend: 'aot', interp: false, pattern: 'diagonal' },
	chicory: { rt: 'chicory', backend: 'interpreter', interp: true, pattern: 'solid' },
	'chicory-jit': { rt: 'chicory', backend: 'jvm-bytecode-compiler', interp: false, pattern: 'hollow' }
};

/** Display labels for legacy short backend names where historical UI labels differ slightly. */
const LEGACY_DISPLAY_LABEL: Record<string, string> = {
	'wasm2c-gcc': 'gcc',
	'w2c2-gcc': 'gcc',
	'wago-go': 'go',
	'wago-tinygo': 'tinygo',
	'wasmer-singlepass': 'singlepass-jit',
	'wasmer-cranelift': 'cranelift-jit',
	'wasmer-llvm': 'llvm-jit'
};

const PATTERN_ORDER: readonly MarkerPattern[] = ['solid', 'hollow', 'diagonal', 'split'];

export interface ResolvedEngineMeta {
	engine: string;
	rt: string;
	backendId: string;
	backendLabel: string;
	kind: string;
	interp: boolean;
	color: string;
	pattern: MarkerPattern;
	cliId?: string;
}

const adapterMap = new Map<string, AdapterManifest>();

function normalizeManifest(raw: AdapterManifest): AdapterManifest {
	return {
		...raw,
		id: raw.id.trim(),
		name: raw.name || raw.id,
		enabled: raw.enabled ?? true,
		backends: Array.isArray(raw.backends) ? raw.backends : [],
		platforms: Array.isArray(raw.platforms) ? raw.platforms : [],
		notes: Array.isArray(raw.notes) ? raw.notes : []
	};
}

// Load engine manifests from engines/*/engine.json + engines/*/features.json.
const engineFeatureById = new Map<string, Record<string, AdapterFeatureManifest>>();
for (const [path, doc] of Object.entries(rawEngineFeatures)) {
	const m = path.match(/engines\/([^/]+)\/features\.json$/);
	const eid = doc?.engine || m?.[1];
	if (eid && doc?.features) engineFeatureById.set(eid, doc.features);
}
for (const manifest of Object.values(rawEngineManifests)) {
	if (!manifest?.id) continue;
	const feats = engineFeatureById.get(manifest.id) ?? manifest.features;
	adapterMap.set(manifest.id, normalizeManifest({ ...manifest, features: feats }));
}

export function declaredFeature(rt: string, featureId: string): AdapterFeatureManifest | undefined {
	const ad = adapterMap.get(rt);
	if (!ad?.features) return undefined;
	return ad.features[featureId];
}

function deterministicColor(key: string): string {
	let hash = 0;
	for (const ch of key) hash = (Math.imul(hash, 31) + ch.charCodeAt(0)) >>> 0;
	return `hsl(${hash % 360} 65% 60%)`;
}

export function adapterColor(adapterId: string): string {
	if (Object.hasOwn(CSS_VAR_COLORS, adapterId)) return CSS_VAR_COLORS[adapterId];
	const ad = adapterMap.get(adapterId);
	if (ad?.color) return ad.color;
	return deterministicColor(adapterId);
}

export function uiEngineIdFor(adapterId: string, backendId: string): string {
	const canonical = `${adapterId}-${backendId}`;
	return CANONICAL_TO_UI[canonical] ?? canonical;
}

function orderedBackends(ad: AdapterManifest): AdapterBackendManifest[] {
	const list = [...(ad.backends ?? [])];
	// Put default backend first so it always receives the 'solid' marker pattern.
	list.sort((a, b) => Number(Boolean(b.default)) - Number(Boolean(a.default)));
	return list;
}

function kindToExecLabel(kind?: string): string {
	const k = (kind || '').toLowerCase();
	if (k === 'interpreter') return 'Interpreter';
	if (k === 'aot') return 'AOT';
	if (k.includes('jit')) return 'JIT';
	return 'Compiler';
}

function platformsToArch(platforms?: string[]): string[] {
	const arches = new Set<string>();
	for (const p of platforms ?? []) {
		const arch = p.split('/')[1]?.toLowerCase();
		if (arch === 'arm64' || arch === 'aarch64') arches.add('ARM64');
		else if (arch === 'amd64' || arch === 'x86_64' || arch === 'x64') arches.add('AMD64');
		else if (arch) arches.add(arch);
	}
	return arches.size ? [...arches] : ['AMD64', 'ARM64'];
}

function deriveWasi(features?: Record<string, AdapterFeatureManifest>): string {
	if (!features) return 'not measured';
	const p1 = features['wasi-p1']?.status;
	const p2 = features['wasi-p2']?.status;
	const fmtVer = (ver: string, st?: string) => {
		if (st === 'default') return ver;
		if (st === 'plugin') return `${ver} (plugin)`;
		if (st === 'flag') return `${ver} (flag)`;
		if (st === 'partial') return `${ver} (partial)`;
		if (st === 'in-progress') return `${ver} (in progress)`;
		return null;
	};
	const parts = [fmtVer('0.1', p1), fmtVer('0.2', p2)].filter((x): x is string => Boolean(x));
	if (parts.length) return parts.join(' · ');
	if ((p1 === 'unsupported' || p1 === 'not-planned') && (p2 === 'unsupported' || p2 === 'not-planned')) return '—';
	return 'not measured';
}

function deriveComponentModel(features?: Record<string, AdapterFeatureManifest>): SupportCode {
	const st = features?.['component-model']?.status;
	if (st === 'default') return 'y';
	if (st === 'flag' || st === 'plugin') return 'f';
	if (st === 'partial' || st === 'in-progress') return 'p';
	if (st === 'unsupported') return 'n';
	if (st === 'not-planned' || st === 'na') return '-';
	return '?';
}

export function adapterToRuntime(ad: AdapterManifest): Runtime {
	const backends = orderedBackends(ad);
	const exec = [...new Set(backends.map((b) => kindToExecLabel(b.kind)))];
	const tiers = backends.map((b) => b.name || b.id).join(' · ') || 'WebAssembly runtime';
	const repo = (ad.repository || '').replace(/^https?:\/\//, '');
	const lang = ad.language || 'Other';
	return {
		id: ad.id,
		name: ad.name || ad.id,
		lang,
		exec: exec.length ? exec : ['Compiler'],
		tiers,
		arch: platformsToArch(ad.platforms),
		wasi: deriveWasi(ad.features),
		cm: deriveComponentModel(ad.features),
		repo,
		website: ad.website || undefined,
		lic: ad.license || 'not reviewed',
		rel: 'not collected',
		size: 'not measured',
		embed: [lang],
		notes: [...(ad.notes ?? [])]
	};
}

/** Merge live adapter manifests returned by the Go server (/api/summary or /api/v1/engines.json). */
export function mergeAdapterManifests(manifests: readonly AdapterManifest[]): AdapterManifest[] {
	const added: AdapterManifest[] = [];
	for (const raw of manifests) {
		if (!raw?.id) continue;
		const prev = adapterMap.get(raw.id);
		const normalized = normalizeManifest({
			...prev,
			...raw,
			bindings: raw.bindings?.length ? raw.bindings : prev?.bindings,
			features: raw.features && Object.keys(raw.features).length ? raw.features : prev?.features
		});
		adapterMap.set(normalized.id, normalized);
		if (!prev) added.push(normalized);
	}
	return added;
}

export function allAdapters(): AdapterManifest[] {
	return [...adapterMap.values()].sort((a, b) => a.id.localeCompare(b.id));
}

export function enabledAdapters(): AdapterManifest[] {
	return allAdapters().filter((a) => a.enabled !== false);
}

export function getAdapter(id: string): AdapterManifest | undefined {
	return adapterMap.get(id);
}

/** All UI engine IDs declared by enabled adapters (plus legacy historical aliases needed by tests/compat). */
export function plannedEngineIds(): string[] {
	const ids = new Set<string>();
	for (const ad of allAdapters()) {
		for (const be of orderedBackends(ad)) {
			ids.add(uiEngineIdFor(ad.id, be.id));
		}
	}
	// Legacy aliases that may exist in historical snapshots or baked tests.
	for (const legacy of ['wago', 'wago-go', 'wago-tinygo', 'wasmedge-jit', 'wamr-llvm-jit', 'wizard-v3-int', 'chicory', 'chicory-jit']) {
		ids.add(legacy);
	}
	return [...ids];
}

/** Resolve any UI or canonical engine ID into full runtime/backend/marker metadata. */
export function resolveEngineMeta(engine: string): ResolvedEngineMeta {
	// 1. Check exact match against every declared adapter + backend (both canonical and UI-mapped IDs).
	for (const ad of adapterMap.values()) {
		const backends = orderedBackends(ad);
		// Deduplicate UI IDs per adapter to assign distinct marker patterns cleanly.
		const uiPattern = new Map<string, MarkerPattern>();
		let pIdx = 0;
		for (const be of backends) {
			const uiId = uiEngineIdFor(ad.id, be.id);
			if (!uiPattern.has(uiId)) {
				uiPattern.set(uiId, PATTERN_ORDER[Math.min(pIdx, PATTERN_ORDER.length - 1)]);
				pIdx++;
			}
		}
		for (const be of backends) {
			const canonical = `${ad.id}-${be.id}`;
			const uiId = uiEngineIdFor(ad.id, be.id);
			if (engine === uiId || engine === canonical) {
				const pattern = LEGACY_BACKEND_OVERRIDES[engine]?.pattern ?? uiPattern.get(uiId) ?? 'solid';
				const label = LEGACY_DISPLAY_LABEL[engine] ?? be.id;
				const interp = (be.kind || '').toLowerCase() === 'interpreter' || /interp/i.test(be.id);
				return {
					engine,
					rt: ad.id,
					backendId: be.id,
					backendLabel: label,
					kind: be.description || be.name || be.kind || '',
					interp,
					color: adapterColor(ad.id),
					pattern,
					cliId: canonical
				};
			}
		}
	}

	// 2. Check legacy/historical alias table.
	if (Object.hasOwn(LEGACY_BACKEND_OVERRIDES, engine)) {
		const leg = LEGACY_BACKEND_OVERRIDES[engine];
		return {
			engine,
			rt: leg.rt,
			backendId: leg.backend,
			backendLabel: LEGACY_DISPLAY_LABEL[engine] ?? leg.backend,
			kind: leg.interp ? 'interpreter' : '',
			interp: Boolean(leg.interp),
			color: adapterColor(leg.rt),
			pattern: leg.pattern ?? 'solid'
		};
	}

	// 3. Prefix match against a known adapter (e.g. `<adapter>-<new-backend>` or `wago-pr906`).
	let bestAdapter: AdapterManifest | undefined;
	for (const ad of adapterMap.values()) {
		if (engine === ad.id || engine.startsWith(ad.id + '-')) {
			if (!bestAdapter || ad.id.length > bestAdapter.id.length) bestAdapter = ad;
		}
	}
	if (bestAdapter) {
		const suffix = engine === bestAdapter.id ? (orderedBackends(bestAdapter)[0]?.id ?? '') : engine.slice(bestAdapter.id.length + 1);
		const matchedBe = bestAdapter.backends?.find((b) => b.id === suffix);
		const interp = matchedBe ? (matchedBe.kind || '').toLowerCase() === 'interpreter' : /interp|int\b/i.test(suffix);
		return {
			engine,
			rt: bestAdapter.id,
			backendId: suffix,
			backendLabel: suffix,
			kind: matchedBe?.description || matchedBe?.name || '',
			interp,
			color: adapterColor(bestAdapter.id),
			pattern: engine === bestAdapter.id ? 'solid' : 'hollow',
			cliId: matchedBe ? `${bestAdapter.id}-${matchedBe.id}` : undefined
		};
	}

	// 4. Completely unknown engine (e.g. brand-new runtime not yet in adapterMap): parse `<rt>-<backend>` gracefully.
	const clean = engine.replace(/-gcc$/, '');
	const dash = clean.indexOf('-');
	const rt = dash > 0 ? clean.slice(0, dash) : clean;
	const be = dash > 0 ? clean.slice(dash + 1) : '';
	const interp = /interp/i.test(be);
	return {
		engine,
		rt,
		backendId: be,
		backendLabel: be,
		kind: '',
		interp,
		color: deterministicColor(rt),
		pattern: be && interp ? 'hollow' : 'solid'
	};
}

/** Build the CLI engine alias lookup map (CLI ID <-> UI engine ID) dynamically from adapters. */
export function buildCliEngineRegistry(legacyAliases: Record<string, string>): {
	registry: Record<string, string>;
	reverse: Record<string, string>;
} {
	const registry: Record<string, string> = { ...legacyAliases };
	for (const ad of adapterMap.values()) {
		for (const be of ad.backends ?? []) {
			const cliId = `${ad.id}-${be.id}`;
			const uiId = uiEngineIdFor(ad.id, be.id);
			if (!registry[cliId]) registry[cliId] = uiId;
		}
	}
	const reverse: Record<string, string> = {};
	for (const [cliId, uiId] of Object.entries(registry)) {
		// Prefer legacyAliases entries first (they come first in registry) when reversing UI -> CLI.
		if (!reverse[uiId]) reverse[uiId] = cliId;
	}
	return { registry, reverse };
}

/** Ecosystem bucket derived directly from engines/<id>/engine.json (`ecosystem`, then `language`). */
export function adapterPlatformBucket(rt: string): EngineEcosystem {
	const k = rt.toLowerCase().replace(/\s+/g, '');
	const base = k.split('-')[0];
	const ad = adapterMap.get(k) ?? adapterMap.get(base);
	if (ad) {
		if (ad.ecosystem) return ad.ecosystem;
		const jsBuiltins = ad.features?.['js-string-builtins']?.status;
		const jspi = ad.features?.['jspi']?.status;
		const isJsActive = (s?: string) => Boolean(s && s !== 'na' && s !== 'not-planned' && s !== 'unsupported');
		if (isJsActive(jsBuiltins) || isJsActive(jspi)) return 'JS';
		const lang = (ad.language || '').toLowerCase();
		if (lang === 'go') return 'Go';
		if (lang === 'java' || lang === 'kotlin' || lang.includes('jvm')) return 'JVM';
		return 'Systems';
	}
	return 'Systems';
}
