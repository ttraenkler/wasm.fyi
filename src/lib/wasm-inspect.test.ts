import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { inspectWasmBinary } from './wasm-inspect';

const readWasm = (rel: string) => new Uint8Array(fs.readFileSync(path.resolve(rel)));

describe('inspectWasmBinary', () => {
	it('rejects non-wasm files cleanly', () => {
		const res = inspectWasmBinary(new Uint8Array([1, 2, 3, 4, 5, 6, 7, 8]), 'bad.bin');
		expect(res.error).toBeTruthy();
		expect(res.features).toEqual([]);
	});

	it('detects Component Model binaries and WASI 0.2 interfaces', () => {
		const header = new Uint8Array([0x00, 0x61, 0x73, 0x6d, 0x0d, 0x00, 0x01, 0x00]);
		const iface = new TextEncoder().encode('wasi:cli/stdout@0.2.0');
		const bin = new Uint8Array(header.length + iface.length);
		bin.set(header, 0);
		bin.set(iface, header.length);
		const res = inspectWasmBinary(bin, 'comp.wasm');
		expect(res.isComponent).toBe(true);
		expect(res.features).toContain('component-model');
		expect(res.features).toContain('wasi-p2');
	});

	it('detects real feature corpus binaries accurately', () => {
		const cases: [string, string][] = [
			['corpora/features/simd/v128-mem-and-lanes/out.wasm', 'simd'],
			['corpora/features/memory64/i64-memory-load-store/out.wasm', 'memory64'],
			['corpora/features/tail-call/return-call-mutual/out.wasm', 'tail-call'],
			['corpora/features/bulk-memory/memory-copy-overlap/out.wasm', 'bulk-memory'],
			['corpora/features/multi-value/multi-return-func/out.wasm', 'multi-value'],
			['corpora/features/sign-extension/i32-extend8-16-s/out.wasm', 'sign-extension'],
			['corpora/features/wide-arithmetic/i64-add128-sub128/out.wasm', 'wide-arithmetic'],
			['corpora/features/multi-memory/two-memories-copy/out.wasm', 'multi-memory'],
			['corpora/features/threads/atomic-rmw-i32-i64/out.wasm', 'threads'],
			['corpora/features/gc/struct-new-get-set/out.wasm', 'gc']
		];
		for (const [rel, expectedFeat] of cases) {
			if (!fs.existsSync(rel)) continue;
			const res = inspectWasmBinary(readWasm(rel), path.basename(rel));
			expect(res.error).toBeUndefined();
			expect(res.features, `${rel} should detect ${expectedFeat}`).toContain(expectedFeat);
		}
	});
});
