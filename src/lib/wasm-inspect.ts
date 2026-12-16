/**
 * Zero-dependency, client-side WebAssembly binary inspector.
 * Parses a `.wasm` module (or Component Model binary) in-memory to detect:
 * - Post-MVP Wasm proposals used (matching `engines/features-catalog.json` IDs)
 * - WASI preview imports (`wasi-p1`, `wasi-p2`, `wasi-p3`) & JS builtins
 * - Toolchain / source language hints from the `producers` custom section
 */

export interface WasmInspection {
	fileName: string;
	bytes: number;
	isComponent: boolean;
	features: string[];
	imports: string[];
	producers: string[];
	error?: string;
}

class Reader {
	pos = 0;
	readonly len: number;
	constructor(readonly buf: Uint8Array) {
		this.len = buf.length;
	}
	eof() {
		return this.pos >= this.len;
	}
	u8(): number {
		if (this.pos >= this.len) return 0;
		return this.buf[this.pos++];
	}
	u32(): number {
		let res = 0;
		let shift = 0;
		while (this.pos < this.len && shift < 35) {
			const b = this.buf[this.pos++];
			res |= (b & 0x7f) << shift;
			if ((b & 0x80) === 0) break;
			shift += 7;
		}
		return res >>> 0;
	}
	s32(): number {
		let res = 0;
		let shift = 0;
		let b = 0;
		while (this.pos < this.len && shift < 35) {
			b = this.buf[this.pos++];
			res |= (b & 0x7f) << shift;
			shift += 7;
			if ((b & 0x80) === 0) break;
		}
		if (shift < 32 && (b & 0x40) !== 0) res |= -(1 << shift);
		return res;
	}
	skipLeb(): void {
		let count = 0;
		while (this.pos < this.len && count < 10) {
			const b = this.buf[this.pos++];
			if ((b & 0x80) === 0) break;
			count++;
		}
	}
	bytes(n: number): Uint8Array {
		const end = Math.min(this.len, this.pos + n);
		const slice = this.buf.subarray(this.pos, end);
		this.pos = end;
		return slice;
	}
	str(): string {
		const n = this.u32();
		const b = this.bytes(n);
		try {
			return new TextDecoder('utf-8', { fatal: false }).decode(b);
		} catch {
			return '';
		}
	}
	skip(n: number) {
		this.pos = Math.min(this.len, this.pos + n);
	}
}

function scanValType(r: Reader, feats: Set<string>) {
	const t = r.u8();
	if (t === 0x7b) feats.add('simd');
	else if (t === 0x6f || t === 0x70) feats.add('reference-types');
	else if (t === 0x63 || t === 0x64) {
		feats.add('typed-function-references');
		const ht = r.s32();
		if (ht < 0) {
			// Abstract heap types from GC (eq, i31, struct, array, any, none, nofunc, noextern)
			const abs = ht & 0x7f;
			if ([0x6d, 0x6c, 0x6b, 0x6a, 0x6e, 0x71, 0x72, 0x73].includes(abs)) feats.add('gc');
		}
	} else if ([0x6d, 0x6c, 0x6b, 0x6a, 0x6e, 0x71, 0x72, 0x73].includes(t)) {
		feats.add('gc');
	}
}

function scanLimits(r: Reader, feats: Set<string>, isMemory: boolean) {
	const flags = r.u8();
	if (isMemory) {
		if (flags & 0x04) feats.add('memory64');
		if (flags & 0x02) feats.add('threads');
	}
	r.skipLeb(); // min
	if (flags & 0x01) r.skipLeb(); // max
}

function scanConstExpr(r: Reader, endPos: number, feats: Set<string>) {
	let depth = 0;
	while (r.pos < endPos) {
		const op = r.u8();
		if (op === 0x0b) {
			if (depth === 0) break;
			depth--;
		} else if (op === 0x41 || op === 0x42) {
			r.skipLeb();
		} else if (op === 0x43) {
			r.skip(4);
		} else if (op === 0x44) {
			r.skip(8);
		} else if (op === 0x23) {
			r.u32();
		} else if (op === 0xd0) {
			feats.add('reference-types');
			r.skipLeb();
		} else if (op === 0xd2) {
			feats.add('reference-types');
			r.u32();
		} else if (op === 0x6a || op === 0x6b || op === 0x6c || op === 0x7c || op === 0x7d || op === 0x7e) {
			feats.add('extended-const');
		} else if (op === 0xfb) {
			feats.add('gc');
			const sub = r.u32();
			if (sub <= 4 || sub === 6 || sub === 7) r.u32();
			if (sub === 7) r.u32();
		} else if (op === 0xfd) {
			feats.add('simd');
			const sub = r.u32();
			if (sub === 12) r.skip(16);
		}
	}
}

function scanCodeBody(r: Reader, endPos: number, feats: Set<string>) {
	// Locals
	const localDeclCount = r.u32();
	for (let i = 0; i < localDeclCount && r.pos < endPos; i++) {
		r.u32(); // count
		scanValType(r, feats);
	}
	// Instruction stream
	while (r.pos < endPos) {
		const op = r.u8();
		switch (op) {
			case 0x00:
			case 0x01:
			case 0x05:
			case 0x0b:
			case 0x0f:
			case 0x1a:
			case 0x1b:
				break;
			case 0x02:
			case 0x03:
			case 0x04: {
				// blocktype: 0x40 (empty), valtype, or s33 typeidx (multi-value if typeidx >= 0)
				const bt = r.buf[r.pos];
				if (bt === 0x40) {
					r.u8();
				} else if (bt === 0x7f || bt === 0x7e || bt === 0x7d || bt === 0x7c) {
					r.u8();
				} else if (bt === 0x7b || bt === 0x6f || bt === 0x70 || bt === 0x63 || bt === 0x64) {
					scanValType(r, feats);
				} else {
					const idx = r.s32();
					if (idx >= 0) feats.add('multi-value');
				}
				break;
			}
			case 0x06: // try
			case 0x07: // catch
			case 0x08: // throw
			case 0x09: // rethrow
			case 0x18: // delegate
			case 0x19: // catch_all
			case 0x1f: // try_table
				feats.add('exceptions');
				if (op === 0x06) r.skipLeb();
				else if (op === 0x07 || op === 0x08 || op === 0x09 || op === 0x18) r.u32();
				else if (op === 0x1f) {
					r.skipLeb();
					const n = r.u32();
					for (let i = 0; i < n && r.pos < endPos; i++) {
						const kind = r.u8();
						if (kind === 0 || kind === 1) r.u32();
						r.u32();
					}
				}
				break;
			case 0x0c:
			case 0x0d:
			case 0x10:
			case 0x20:
			case 0x21:
			case 0x22:
			case 0x23:
			case 0x24:
				r.u32();
				break;
			case 0x0e: {
				// br_table
				const n = r.u32();
				for (let i = 0; i <= n && r.pos < endPos; i++) r.u32();
				break;
			}
			case 0x11: // call_indirect
				r.u32();
				r.u32();
				break;
			case 0x12: // return_call
				feats.add('tail-call');
				r.u32();
				break;
			case 0x13: // return_call_indirect
				feats.add('tail-call');
				r.u32();
				r.u32();
				break;
			case 0x14: // call_ref
				feats.add('typed-function-references');
				r.u32();
				break;
			case 0x15: // return_call_ref
				feats.add('tail-call');
				feats.add('typed-function-references');
				r.u32();
				break;
			case 0x1c: {
				// typed select
				feats.add('reference-types');
				const n = r.u32();
				for (let i = 0; i < n && r.pos < endPos; i++) scanValType(r, feats);
				break;
			}
			case 0x25:
			case 0x26:
				feats.add('reference-types');
				r.u32();
				break;
			case 0x3f:
			case 0x40: {
				const memIdx = r.u32();
				if (memIdx > 0) feats.add('multi-memory');
				break;
			}
			case 0x41:
			case 0x42:
				r.skipLeb();
				break;
			case 0x43:
				r.skip(4);
				break;
			case 0x44:
				r.skip(8);
				break;
			case 0xc0:
			case 0xc1:
			case 0xc2:
			case 0xc3:
			case 0xc4:
				feats.add('sign-extension');
				break;
			case 0xd0: // ref.null
				feats.add('reference-types');
				r.skipLeb();
				break;
			case 0xd1: // ref.is_null
				feats.add('reference-types');
				break;
			case 0xd2: // ref.func
				feats.add('reference-types');
				r.u32();
				break;
			case 0xd3: // ref.eq
				feats.add('gc');
				break;
			case 0xd4: // ref.as_non_null
				feats.add('typed-function-references');
				break;
			case 0xd5:
			case 0xd6: // br_on_null / br_on_non_null
				feats.add('typed-function-references');
				r.u32();
				break;
			case 0xfb: {
				// GC prefix
				feats.add('gc');
				const sub = r.u32();
				// Most GC ops take 1–2 u32 indices; skip conservatively to end of body if complex.
				if (sub <= 5) {
					r.u32();
					if (sub >= 2) r.u32();
				} else if (sub >= 6 && sub <= 19) {
					r.u32();
					if (sub === 7 || sub === 8 || sub === 9 || sub === 17) r.u32();
					if (sub === 8 || sub === 9) r.u32();
				} else if (sub === 20 || sub === 21 || sub === 22 || sub === 23) {
					r.skipLeb();
				} else if (sub === 24 || sub === 25) {
					r.u8();
					r.u32();
					r.skipLeb();
					r.skipLeb();
				}
				break;
			}
			case 0xfc: {
				const sub = r.u32();
				if (sub <= 7) {
					feats.add('nontrapping-fptoint');
				} else if (sub === 8) {
					feats.add('bulk-memory');
					r.u32();
					if (r.u32() > 0) feats.add('multi-memory');
				} else if (sub === 9) {
					feats.add('bulk-memory');
					r.u32();
				} else if (sub === 10) {
					feats.add('bulk-memory');
					const d = r.u32();
					const s = r.u32();
					if (d > 0 || s > 0) feats.add('multi-memory');
				} else if (sub === 11) {
					feats.add('bulk-memory');
					if (r.u32() > 0) feats.add('multi-memory');
				} else if (sub === 12 || sub === 14) {
					feats.add('reference-types');
					r.u32();
					r.u32();
				} else if (sub === 13 || sub === 15 || sub === 16 || sub === 17) {
					feats.add('reference-types');
					r.u32();
				} else if (sub >= 19 && sub <= 22) {
					feats.add('wide-arithmetic');
				}
				break;
			}
			case 0xfd: {
				const sub = r.u32();
				if (sub >= 256) feats.add('relaxed-simd');
				else feats.add('simd');
				// Memory ops (0..11, 84..93) have memarg (+ laneidx for 84..91)
				if (sub <= 11 || (sub >= 92 && sub <= 93)) {
					const align = r.u32();
					if (align & 0x40) {
						if (r.u32() > 0) feats.add('multi-memory');
					}
					r.skipLeb();
				} else if (sub >= 84 && sub <= 91) {
					const align = r.u32();
					if (align & 0x40) {
						if (r.u32() > 0) feats.add('multi-memory');
					}
					r.skipLeb();
					r.u8(); // laneidx
				} else if (sub === 12 || sub === 13) {
					r.skip(16); // v128.const / i8x16.shuffle
				} else if (sub >= 21 && sub <= 34) {
					r.u8(); // extract/replace lane
				}
				break;
			}
			case 0xfe: {
				feats.add('threads');
				const sub = r.u32();
				if (sub === 3) {
					r.u8(); // atomic.fence
				} else {
					const align = r.u32();
					if (align & 0x40) {
						if (r.u32() > 0) feats.add('multi-memory');
					}
					r.skipLeb();
				}
				break;
			}
			default:
				// Memory loads/stores 0x28..0x3e have memarg (align, offset)
				if (op >= 0x28 && op <= 0x3e) {
					const align = r.u32();
					if (align & 0x40) {
						if (r.u32() > 0) feats.add('multi-memory');
					}
					r.skipLeb();
				}
				break;
		}
	}
}

export function inspectWasmBinary(bytes: Uint8Array, fileName = 'module.wasm'): WasmInspection {
	const base: WasmInspection = {
		fileName,
		bytes: bytes.length,
		isComponent: false,
		features: [],
		imports: [],
		producers: []
	};

	if (bytes.length < 8 || bytes[0] !== 0x00 || bytes[1] !== 0x61 || bytes[2] !== 0x73 || bytes[3] !== 0x6d) {
		return { ...base, error: 'Not a valid WebAssembly binary (missing \\0asm magic header).' };
	}

	const feats = new Set<string>();
	const imports = new Set<string>();
	const producers = new Set<string>();

	// Component Model binary header: 00 61 73 6d <version 2B> <layer 2B = 01 00>
	const isComponent = bytes[6] === 0x01 && bytes[7] === 0x00 && bytes[4] >= 0x0a;
	if (isComponent) {
		feats.add('component-model');
		// Quick ASCII scan inside component binary for WASI 0.2 / 0.3 interface names
		const text = new TextDecoder('latin1').decode(bytes);
		if (/wasi:[a-z0-9-]+\/[a-z0-9-]+@0\.3\./i.test(text)) feats.add('wasi-p3');
		else if (/wasi:[a-z0-9-]+\/[a-z0-9-]+@0\.2\./i.test(text)) feats.add('wasi-p2');
		else if (/wasi_snapshot_preview1/i.test(text)) feats.add('wasi-p1');
		return {
			...base,
			isComponent: true,
			features: [...feats].sort(),
			imports: [...imports],
			producers: [...producers]
		};
	}

	const r = new Reader(bytes);
	r.skip(8);

	let memoryCount = 0;
	let tableCount = 0;
	const mutableGlobals = new Set<number>();
	let globalIndex = 0;

	while (!r.eof()) {
		const secId = r.u8();
		const secSize = r.u32();
		const secEnd = Math.min(r.len, r.pos + secSize);

		if (secId === 0) {
			// Custom section
			const name = r.str();
			if (name === 'metadata.code.branch_hint') {
				feats.add('branch-hinting');
			} else if (name === 'producers') {
				const fieldCount = r.u32();
				for (let i = 0; i < fieldCount && r.pos < secEnd; i++) {
					const fieldName = r.str();
					const valCount = r.u32();
					for (let j = 0; j < valCount && r.pos < secEnd; j++) {
						const tool = r.str();
						const ver = r.str();
						if (tool && (fieldName === 'language' || fieldName === 'processed-by')) {
							producers.add(ver ? `${tool} ${ver}` : tool);
						}
					}
				}
			}
		} else if (secId === 1) {
			// Type section
			const count = r.u32();
			for (let i = 0; i < count && r.pos < secEnd; i++) {
				const form = r.u8();
				if (form === 0x60) {
					const np = r.u32();
					for (let j = 0; j < np && r.pos < secEnd; j++) scanValType(r, feats);
					const nr = r.u32();
					if (nr > 1) feats.add('multi-value');
					for (let j = 0; j < nr && r.pos < secEnd; j++) scanValType(r, feats);
				} else if (form === 0x5f || form === 0x5e || form === 0x4e || form === 0x4f || form === 0x50) {
					feats.add('gc');
					break; // Complex GC type group; skip remainder of section safely
				} else {
					break;
				}
			}
		} else if (secId === 2) {
			// Import section
			const count = r.u32();
			for (let i = 0; i < count && r.pos < secEnd; i++) {
				const mod = r.str();
				const field = r.str();
				if (mod) imports.add(mod);
				if (mod === 'wasi_snapshot_preview1' || mod === 'wasi_unstable') feats.add('wasi-p1');
				else if (/^wasi:.*@0\.3\./i.test(mod)) feats.add('wasi-p3');
				else if (/^wasi:.*@0\.2\./i.test(mod)) feats.add('wasi-p2');
				else if (mod === 'wasm:js-string') feats.add('js-string-builtins');
				void field;

				const kind = r.u8();
				if (kind === 0x00) {
					r.u32(); // typeidx
				} else if (kind === 0x01) {
					tableCount++;
					if (tableCount > 1) feats.add('reference-types');
					scanValType(r, feats);
					scanLimits(r, feats, false);
				} else if (kind === 0x02) {
					memoryCount++;
					if (memoryCount > 1) feats.add('multi-memory');
					scanLimits(r, feats, true);
				} else if (kind === 0x03) {
					scanValType(r, feats);
					const mut = r.u8();
					if (mut === 1) {
						mutableGlobals.add(globalIndex);
						feats.add('mutable-globals');
					}
					globalIndex++;
				} else if (kind === 0x04) {
					feats.add('exceptions');
					r.u8();
					r.u32();
				}
			}
		} else if (secId === 4) {
			// Table section
			const count = r.u32();
			tableCount += count;
			if (tableCount > 1) feats.add('reference-types');
			for (let i = 0; i < count && r.pos < secEnd; i++) {
				const b = r.buf[r.pos];
				if (b === 0x40) {
					// Table with init expression (GC / typed-func-ref)
					feats.add('typed-function-references');
					r.u8();
					r.u8();
					scanValType(r, feats);
					scanLimits(r, feats, false);
					scanConstExpr(r, secEnd, feats);
				} else {
					scanValType(r, feats);
					scanLimits(r, feats, false);
				}
			}
		} else if (secId === 5) {
			// Memory section
			const count = r.u32();
			memoryCount += count;
			if (memoryCount > 1) feats.add('multi-memory');
			for (let i = 0; i < count && r.pos < secEnd; i++) {
				scanLimits(r, feats, true);
			}
		} else if (secId === 6) {
			// Global section
			const count = r.u32();
			for (let i = 0; i < count && r.pos < secEnd; i++) {
				scanValType(r, feats);
				const mut = r.u8();
				if (mut === 1) mutableGlobals.add(globalIndex);
				globalIndex++;
				scanConstExpr(r, secEnd, feats);
			}
		} else if (secId === 7) {
			// Export section
			const count = r.u32();
			for (let i = 0; i < count && r.pos < secEnd; i++) {
				r.str();
				const kind = r.u8();
				const idx = r.u32();
				if (kind === 0x03 && mutableGlobals.has(idx)) {
					feats.add('mutable-globals');
				}
			}
		} else if (secId === 10) {
			// Code section
			const count = r.u32();
			for (let i = 0; i < count && r.pos < secEnd; i++) {
				const bodySize = r.u32();
				const bodyEnd = Math.min(secEnd, r.pos + bodySize);
				scanCodeBody(r, bodyEnd, feats);
				r.pos = bodyEnd;
			}
		} else if (secId === 12) {
			// DataCount section (introduced by bulk-memory)
			feats.add('bulk-memory');
		} else if (secId === 13) {
			// Tag section (exception handling)
			feats.add('exceptions');
		}

		r.pos = secEnd;
	}

	return {
		...base,
		features: [...feats].sort(),
		imports: [...imports].sort(),
		producers: [...producers]
	};
}
