import { describe, expect, it, vi } from 'vitest';
vi.unmock('../view-data');
import {
	allAdapters,
	declaredFeature,
	mergeAdapterManifests,
	resolveEngineMeta,
	uiEngineIdFor
} from './adapters';
import { engineMarker } from './engine-marker';
import { execOf, langOf, platformOf, runtimeRegistry, syncRuntimeRegistry } from './runtimes';
import { reproductionCommand } from '../reproduce';

describe('data-driven engines from engines/*/manifest.json + backends/*.json', () => {
	it('loads unified features + interfaces, per-backend overrides, and backend toolchains cleanly', () => {
		expect(declaredFeature('wasmtime', 'wasi-p2')?.status).toBe('default');
		expect(declaredFeature('wasmtime', 'wasi-p3')?.status).toBe('flag');
		expect(declaredFeature('wasmtime', 'gc', 'cranelift')?.status).toBe('flag');
		expect(declaredFeature('wasmtime', 'gc', 'winch')?.status).toBe('unsupported');
		expect(declaredFeature('wasmer', 'simd', 'cranelift')?.status).toBe('default');
		expect(declaredFeature('wasmer', 'simd', 'singlepass')?.status).toBe('unsupported');

		const wago = allAdapters().find((a) => a.id === 'wago');
		expect(wago?.backends?.map((b) => [b.id, b.toolchain])).toEqual([
			['go', 'go'],
			['tinygo', 'tinygo']
		]);
		const wasm2c = allAdapters().find((a) => a.id === 'wasm2c');
		expect(wasm2c?.backends?.map((b) => [b.id, b.toolchain])).toEqual([
			['cc', 'cc'],
			['clang', 'clang'],
			['gcc', 'gcc']
		]);
	});
	it('auto-discovers cleverwasm with correct metadata, markers, exec model, language, and CLI command', () => {
		expect(allAdapters().some((a) => a.id === 'cleverwasm')).toBe(true);
		const rt = runtimeRegistry.find((r) => r.id === 'cleverwasm');
		expect(rt).toBeDefined();
		expect(rt?.name).toBe('cleverWASM');
		expect(rt?.lang).toBe('CleverLang');
		expect(rt?.lic).toContain('Apache-2.0');

		const jit = resolveEngineMeta('cleverwasm-jit');
		expect(jit.rt).toBe('cleverwasm');
		expect(jit.backendLabel).toBe('jit');
		expect(jit.interp).toBe(false);
		expect(jit.pattern).toBe('solid');
		expect(jit.color).toBe('oklch(0.76 0.14 175)');

		const interp = resolveEngineMeta('cleverwasm-interpreter');
		expect(interp.rt).toBe('cleverwasm');
		expect(interp.backendLabel).toBe('interpreter');
		expect(interp.interp).toBe(true);
		expect(interp.pattern).toBe('hollow');
		expect(interp.color).toBe('oklch(0.76 0.14 175)');

		expect(engineMarker('cleverwasm-jit')).toEqual({
			runtime: 'cleverwasm',
			color: 'oklch(0.76 0.14 175)',
			pattern: 'solid'
		});
		expect(engineMarker('cleverwasm-interpreter')).toEqual({
			runtime: 'cleverwasm',
			color: 'oklch(0.76 0.14 175)',
			pattern: 'hollow'
		});

		expect(langOf({ rt: 'cleverwasm' })).toBe('CleverLang');
		expect(platformOf({ rt: 'cleverwasm' })).toBe('Systems');
		expect(execOf({ id: 'engine:cleverwasm-jit', rt: 'cleverwasm', ver: '1', be: 'jit', kind: 'jit', col: jit.color, hollow: false, interp: false, label: 'jit' })).toBe('compiler');
		expect(execOf({ id: 'engine:cleverwasm-interpreter', rt: 'cleverwasm', ver: '1', be: 'interpreter', kind: 'interpreter', col: interp.color, hollow: true, interp: true, label: 'interpreter' })).toBe('interpreter');

		const cmd = reproductionCommand({ engines: [{ engine: 'cleverwasm-jit' }], workloads: ['json/serde-json'] });
		expect(cmd.command).toContain('--engines cleverwasm-jit');
	});

	it('wires up a brand-new live adapter manifest dynamically with zero code changes', () => {
		const synthetic = {
			id: 'foowasm',
			name: 'FooWasm',
			language: 'Zig',
			license: 'MIT',
			repository: 'https://github.com/example/foowasm',
			website: 'https://foowasm.example',
			color: 'oklch(0.74 0.15 210)',
			platforms: ['darwin/arm64', 'linux/amd64'],
			backends: [
				{ id: 'jit', name: 'Foo JIT', kind: 'jit', default: true },
				{ id: 'vm', name: 'Foo VM', kind: 'interpreter' }
			],
			notes: ['Synthetic test adapter']
		};
		syncRuntimeRegistry([synthetic]);
		mergeAdapterManifests([synthetic]);

		expect(uiEngineIdFor('foowasm', 'jit')).toBe('foowasm-jit');
		expect(uiEngineIdFor('foowasm', 'vm')).toBe('foowasm-vm');
		expect(langOf({ rt: 'foowasm' })).toBe('Zig');
		expect(platformOf({ rt: 'foowasm' })).toBe('Systems');

		const rt = runtimeRegistry.find((r) => r.id === 'foowasm');
		expect(rt?.website).toBe('https://foowasm.example');
		expect(rt?.notes).toEqual(['Synthetic test adapter']);

		const vm = resolveEngineMeta('foowasm-vm');
		expect(vm.interp).toBe(true);
		expect(vm.pattern).toBe('hollow');
		expect(vm.color).toBe('oklch(0.74 0.15 210)');

		const cmd = reproductionCommand({ engines: [{ engine: 'foowasm-jit' }], workloads: ['json/serde-json'] });
		expect(cmd.command).toContain('--engines foowasm-jit');
	});
});
