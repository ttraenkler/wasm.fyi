#!/usr/bin/env python3
"""
Builds and validates the atomic, spec-complete WebAssembly feature test suite in corpora/features/.

Each test targets one focused capability/instruction group of a post-MVP proposal, compiled with
`wasm-tools parse`, positively validated with `wasm-tools validate --features=<required>`,
negatively gated with `wasm-tools validate --features=all,-<feature>` (MUST fail), and verified
against reference oracles (V8 / Wasmtime) for an exact deterministic output (or sanity output +
expected trap). Single-shot execution completes in < 100 ms per JIT/interpreter engine.
"""
import hashlib
import json
import os
import shutil
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))

# Each entry: (feature_id, case_id, title, validate_features, expect_trap, spec_ops, wat_source)
TESTS = [
    # ── Wasm 2.0 Standardized (Phase 5) ───────────────────────────────────
    ("mutable-globals", "export-i32-i64", "Export & mutate mutable i32 and i64 globals", "mutable-global", False,
     ["export (mut i32)", "export (mut i64)", "global.get/set"],
     r"""(module
  (global $g32 (export "g32") (mut i32) (i32.const 10))
  (global $g64 (export "g64") (mut i64) (i64.const 20))
  (func (export "test") (result i32)
    (global.set $g32 (i32.add (global.get $g32) (i32.const 32)))
    (global.set $g64 (i64.add (global.get $g64) (i64.const 80)))
    (i32.add (global.get $g32) (i32.wrap_i64 (global.get $g64)))
  )
)"""),

    ("mutable-globals", "export-f32-f64", "Export & mutate mutable f32 and f64 globals", "mutable-global", False,
     ["export (mut f32)", "export (mut f64)", "global.get/set"],
     r"""(module
  (global $gf32 (export "gf32") (mut f32) (f32.const 3.5))
  (global $gf64 (export "gf64") (mut f64) (f64.const 4.5))
  (func (export "test") (result i32)
    (global.set $gf32 (f32.mul (global.get $gf32) (f32.const 2.0)))
    (global.set $gf64 (f64.mul (global.get $gf64) (f64.const 2.0)))
    (i32.add (i32.trunc_f32_s (global.get $gf32)) (i32.trunc_f64_s (global.get $gf64)))
  )
)"""),

    ("sign-extension", "i32-extend8-16", "i32.extend8_s and i32.extend16_s across positive and negative sign bits", "sign-extension", False,
     ["i32.extend8_s", "i32.extend16_s"],
     r"""(module
  (func (export "test") (result i32)
    (i32.add
      (i32.add (i32.extend8_s (i32.const 0x80)) (i32.extend8_s (i32.const 0x7f)))
      (i32.add (i32.extend16_s (i32.const 0x8000)) (i32.extend16_s (i32.const 0x7fff))))
  )
)"""),

    ("sign-extension", "i64-extend8-16", "i64.extend8_s and i64.extend16_s sign extension into upper 64 bits", "sign-extension", False,
     ["i64.extend8_s", "i64.extend16_s"],
     r"""(module
  (func (export "test") (result i32)
    (local $b i64)
    (local.set $b (i64.add (i64.extend8_s (i64.const 0xff)) (i64.extend16_s (i64.const 0xfffe))))
    (i32.xor (i32.wrap_i64 (local.get $b)) (i32.wrap_i64 (i64.shr_u (local.get $b) (i64.const 32))))
  )
)"""),

    ("sign-extension", "i64-extend32", "i64.extend32_s across 0x80000000 and 0x7fffffff boundaries", "sign-extension", False,
     ["i64.extend32_s"],
     r"""(module
  (func (export "test") (result i32)
    (local $b i64)
    (local.set $b (i64.add (i64.extend32_s (i64.const 0x80000000)) (i64.extend32_s (i64.const 0x7fffffff))))
    (i32.xor (i32.wrap_i64 (local.get $b)) (i32.wrap_i64 (i64.shr_u (local.get $b) (i64.const 32))))
  )
)"""),

    ("saturating-float-to-int", "i32-trunc-sat-f32", "i32.trunc_sat_f32_s/u on NaN, +-Inf, and overflow", "saturating-float-to-int", False,
     ["i32.trunc_sat_f32_s", "i32.trunc_sat_f32_u"],
     r"""(module
  (func (export "test") (result i32)
    (i32.xor
      (i32.add (i32.trunc_sat_f32_s (f32.const nan)) (i32.trunc_sat_f32_s (f32.const inf)))
      (i32.add (i32.trunc_sat_f32_s (f32.const -inf)) (i32.trunc_sat_f32_u (f32.const -5.0))))
  )
)"""),

    ("saturating-float-to-int", "i32-trunc-sat-f64", "i32.trunc_sat_f64_s/u on NaN, +-Inf, and >u32max", "saturating-float-to-int", False,
     ["i32.trunc_sat_f64_s", "i32.trunc_sat_f64_u"],
     r"""(module
  (func (export "test") (result i32)
    (i32.xor
      (i32.add (i32.trunc_sat_f64_u (f64.const 1e20)) (i32.trunc_sat_f64_s (f64.const -1e20)))
      (i32.add (i32.trunc_sat_f64_u (f64.const nan)) (i32.trunc_sat_f64_s (f64.const 42.9))))
  )
)"""),

    ("saturating-float-to-int", "i64-trunc-sat-f32", "i64.trunc_sat_f32_s/u on NaN and +-Inf", "saturating-float-to-int", False,
     ["i64.trunc_sat_f32_s", "i64.trunc_sat_f32_u"],
     r"""(module
  (func (export "test") (result i32)
    (local $x i64)
    (local.set $x (i64.xor (i64.trunc_sat_f32_s (f32.const inf)) (i64.trunc_sat_f32_u (f32.const inf))))
    (local.set $x (i64.add (local.get $x) (i64.trunc_sat_f32_s (f32.const nan))))
    (i32.xor (i32.wrap_i64 (local.get $x)) (i32.wrap_i64 (i64.shr_u (local.get $x) (i64.const 32))))
  )
)"""),

    ("saturating-float-to-int", "i64-trunc-sat-f64", "i64.trunc_sat_f64_s/u on negative, NaN, and +-Inf", "saturating-float-to-int", False,
     ["i64.trunc_sat_f64_s", "i64.trunc_sat_f64_u"],
     r"""(module
  (func (export "test") (result i32)
    (local $x i64)
    (local.set $x (i64.xor (i64.trunc_sat_f64_s (f64.const -inf)) (i64.trunc_sat_f64_u (f64.const -1.0))))
    (local.set $x (i64.add (local.get $x) (i64.trunc_sat_f64_u (f64.const 1000.7))))
    (i32.xor (i32.wrap_i64 (local.get $x)) (i32.wrap_i64 (i64.shr_u (local.get $x) (i64.const 32))))
  )
)"""),

    ("multi-value", "func-multi-return", "Functions returning multiple values (i32, i64)", "multi-value", False,
     ["func (result i32 i64)"],
     r"""(module
  (func $divmod (param $a i32) (param $b i32) (result i32 i64)
    (i32.div_s (local.get $a) (local.get $b))
    (i64.extend_i32_s (i32.rem_s (local.get $a) (local.get $b)))
  )
  (func (export "test") (result i32)
    (local $q i32) (local $r i64)
    (call $divmod (i32.const 100) (i32.const 7))
    (local.set $r) (local.set $q)
    (i32.add (i32.mul (local.get $q) (i32.const 10)) (i32.wrap_i64 (local.get $r)))
  )
)"""),

    ("multi-value", "block-params-results", "Blocks and if-expressions taking params and returning multiple values", "multi-value", False,
     ["block (param ...) (result ...)", "if (param ...) (result ...)"],
     r"""(module
  (func (export "test") (result i32)
    (i32.const 12) (i32.const 5)
    (block (param i32 i32) (result i32 i32)
      (i32.const 1)
      (if (param i32 i32) (result i32 i32)
        (then (i32.add) (i32.const 3))
        (else (i32.sub) (i32.const 1))
      )
    )
    (i32.mul)
  )
)"""),

    ("multi-value", "loop-multi-value", "Loops carrying multiple stack values across back-edges", "multi-value", False,
     ["loop (param i32 i32) (result i32 i32)"],
     r"""(module
  (func (export "test") (result i32)
    (local $sum i32) (local $i i32)
    (i32.const 1) (i32.const 0)
    (loop $L (param i32 i32) (result i32 i32)
      (local.set $sum) (local.set $i)
      (local.set $sum (i32.add (local.get $sum) (local.get $i)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (local.get $i) (local.get $sum)
      (br_if $L (i32.le_s (local.get $i) (i32.const 10)))
    )
    (i32.add)
  )
)"""),

    ("bulk-memory", "memory-fill", "memory.fill writing repeated byte patterns", "bulk-memory", False,
     ["memory.fill"],
     r"""(module
  (memory 1)
  (func (export "test") (result i32)
    (memory.fill (i32.const 16) (i32.const 0x5a) (i32.const 32))
    (i32.add (i32.load (i32.const 16)) (i32.load8_u (i32.const 47)))
  )
)"""),

    ("bulk-memory", "memory-copy", "memory.copy with overlapping forward and backward ranges", "bulk-memory", False,
     ["memory.copy", "overlapping memmove semantics"],
     r"""(module
  (memory 1)
  (data (i32.const 0) "\01\02\03\04\05\06\07\08")
  (func (export "test") (result i32)
    ;; Overlapping forward copy (dst > src)
    (memory.copy (i32.const 2) (i32.const 0) (i32.const 6))
    ;; Overlapping backward copy (dst < src)
    (memory.copy (i32.const 1) (i32.const 3) (i32.const 5))
    (i32.xor (i32.load (i32.const 0)) (i32.load (i32.const 4)))
  )
)"""),

    ("bulk-memory", "memory-init-drop", "Passive data segments with memory.init and data.drop", "bulk-memory", False,
     ["passive data", "memory.init", "data.drop"],
     r"""(module
  (memory 1)
  (data $seg "\10\20\30\40\50\60\70\80")
  (func (export "test") (result i32)
    (memory.init $seg (i32.const 64) (i32.const 2) (i32.const 4))
    (data.drop $seg)
    (i32.load (i32.const 64))
  )
)"""),

    ("bulk-memory", "table-copy-init-drop", "Passive elem segments with table.init, table.copy, and elem.drop", "bulk-memory", False,
     ["passive elem", "table.init", "table.copy", "elem.drop"],
     r"""(module
  (type $fn (func (result i32)))
  (table 8 funcref)
  (elem $e func $f1 $f2)
  (func $f1 (type $fn) (i32.const 17))
  (func $f2 (type $fn) (i32.const 43))
  (func (export "test") (result i32)
    (table.init $e (i32.const 0) (i32.const 0) (i32.const 2))
    (elem.drop $e)
    (table.copy (i32.const 4) (i32.const 0) (i32.const 2))
    (i32.add (call_indirect (type $fn) (i32.const 4)) (call_indirect (type $fn) (i32.const 5)))
  )
)"""),

    ("reference-types", "funcref-ops", "ref.null, ref.is_null, ref.func, and typed select on funcref", "reference-types", False,
     ["ref.null func", "ref.is_null", "ref.func", "select (result funcref)"],
     r"""(module
  (elem declare func $f1 $f2)
  (func $f1 (result i32) (i32.const 11))
  (func $f2 (result i32) (i32.const 22))
  (func (export "test") (result i32)
    (local $r funcref)
    (local.set $r (select (result funcref) (ref.func $f1) (ref.null func) (i32.const 1)))
    (i32.add
      (i32.mul (ref.is_null (ref.null func)) (i32.const 10))
      (i32.eqz (ref.is_null (local.get $r))))
  )
)"""),

    ("reference-types", "table-grow-get-set", "table.size, table.grow, table.get, table.set, and table.fill", "reference-types", False,
     ["table.size", "table.grow", "table.get", "table.set", "table.fill"],
     r"""(module
  (type $fn (func (result i32)))
  (table $t0 2 10 funcref)
  (elem declare func $f1 $f2)
  (func $f1 (type $fn) (i32.const 19))
  (func $f2 (type $fn) (i32.const 29))
  (func (export "test") (result i32)
    (local $old i32)
    (local.set $old (table.grow $t0 (ref.func $f1) (i32.const 3)))
    (table.set $t0 (i32.const 4) (ref.func $f2))
    (table.fill $t0 (i32.const 0) (table.get $t0 (i32.const 4)) (i32.const 2))
    (i32.add
      (i32.add (i32.mul (local.get $old) (i32.const 10)) (table.size $t0))
      (i32.add (call_indirect $t0 (type $fn) (i32.const 0)) (call_indirect $t0 (type $fn) (i32.const 2))))
  )
)"""),

    ("reference-types", "externref-table", "Multiple tables including externref table, ref.null extern, and table.fill", "reference-types", False,
     ["multiple tables", "externref", "ref.null extern", "table.fill externref"],
     r"""(module
  (table $t0 2 funcref)
  (table $t1 4 externref)
  (func (export "test") (result i32)
    (table.fill $t1 (i32.const 0) (ref.null extern) (i32.const 4))
    (i32.add (table.size $t1) (ref.is_null (table.get $t1 (i32.const 3))))
  )
)"""),

    ("simd", "v128-mem-and-lanes", "v128 load/store, load_splat, load64_zero, load_lane, store_lane & extract/replace_lane", "simd", False,
     ["v128.load/store", "v128.load8_splat", "v128.load64_zero", "v128.load32_lane", "v128.store16_lane"],
     r"""(module
  (memory 1)
  (data (i32.const 0) "\01\02\03\04\05\06\07\08\09\0a\0b\0c\0d\0e\0f\10")
  (func (export "test") (result i32)
    (local $v v128)
    (local.set $v (v128.load64_zero (i32.const 0)))
    (local.set $v (v128.load32_lane 2 (i32.const 4) (local.get $v)))
    (local.set $v (i32x4.replace_lane 3 (local.get $v) (i32.const 99)))
    (v128.store (i32.const 64) (local.get $v))
    (v128.store16_lane 1 (i32.const 80) (v128.load8_splat (i32.const 5)))
    (i32.xor
      (i32.add (i32.load (i32.const 64)) (i32.load (i32.const 76)))
      (i32.load16_u (i32.const 80)))
  )
)"""),

    ("simd", "v128-swizzle-shuffle", "i8x16.swizzle, i8x16.shuffle, v128.bitselect & v128 bitwise ops", "simd", False,
     ["i8x16.swizzle", "i8x16.shuffle", "v128.bitselect", "v128.andnot/xor/not/any_true"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $c v128)
    (local.set $a (v128.const i8x16 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16))
    (local.set $b (v128.const i8x16 16 15 14 13 12 11 10 9 8 7 6 5 4 3 2 1))
    (local.set $c (i8x16.swizzle (local.get $a) (v128.const i8x16 15 14 13 12 11 10 9 8 7 6 5 4 3 2 1 0)))
    (local.set $c (i8x16.shuffle 0 16 1 17 2 18 3 19 4 20 5 21 6 22 7 23 (local.get $c) (local.get $b)))
    (local.set $c (v128.bitselect (local.get $c) (v128.not (local.get $a)) (v128.const i32x4 0x0f0f 0xf0f0 0x00ff 0xff00)))
    (local.set $c (v128.andnot (local.get $c) (i32x4.splat (i32.const 1))))
    (i32.add (i32x4.extract_lane 0 (local.get $c)) (v128.any_true (local.get $c)))
  )
)"""),

    ("simd", "int-sat-narrow-extmul", "SIMD saturating arith, avgr_u, extadd_pairwise, extmul, dot_i16x8_s, q15mulr_sat_s, narrow & bitmask", "simd", False,
     ["add_sat_u", "avgr_u", "extadd_pairwise", "extmul", "dot_i16x8_s", "q15mulr_sat_s", "narrow", "bitmask", "all_true"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $c v128) (local $acc i32)
    (local.set $a (v128.const i8x16 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16))
    (local.set $c (i8x16.avgr_u (i8x16.add_sat_u (local.get $a) (i8x16.splat (i32.const 250))) (local.get $a)))
    (local.set $acc (i8x16.bitmask (i8x16.gt_u (local.get $c) (i8x16.splat (i32.const 130)))))
    (local.set $a (i16x8.extadd_pairwise_i8x16_s (local.get $a)))
    (local.set $b (i16x8.extmul_low_i8x16_u (local.get $c) (i8x16.splat (i32.const 3))))
    (local.set $c (i32x4.dot_i16x8_s (local.get $a) (i16x8.q15mulr_sat_s (local.get $b) (i16x8.splat (i32.const 16384)))))
    (local.set $acc (i32.xor (local.get $acc) (i32x4.extract_lane 0 (local.get $c))))
    (local.set $acc (i32.xor (local.get $acc) (i16x8.extract_lane_s 0 (i16x8.narrow_i32x4_s (local.get $c) (local.get $c)))))
    (i32.add (local.get $acc) (i32x4.all_true (v128.const i32x4 1 2 3 4)))
  )
)"""),

    ("simd", "f32x4-ops", "SIMD f32x4 arithmetic, sqrt, pmin/pmax, rounding & trunc_sat conversions", "simd", False,
     ["f32x4.add/mul/sqrt/abs/ceil/pmin", "i32x4.trunc_sat_f32x4_s", "f32x4.convert_i32x4_s"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $c v128)
    (local.set $a (v128.const f32x4 1.5 -2.25 4.0 9.0))
    (local.set $b (v128.const f32x4 2.0 3.0 0.5 1.5))
    (local.set $c (f32x4.add (f32x4.mul (local.get $a) (local.get $b)) (f32x4.sqrt (f32x4.abs (local.get $a)))))
    (local.set $c (f32x4.pmin (f32x4.ceil (local.get $c)) (v128.const f32x4 10.0 10.0 10.0 10.0)))
    (local.set $c (i32x4.trunc_sat_f32x4_s (local.get $c)))
    (i32.xor (i32x4.extract_lane 0 (local.get $c)) (i32x4.extract_lane 2 (local.get $c)))
  )
)"""),

    ("simd", "f64x2-i64x2-ops", "SIMD f64x2 arithmetic, promote/demote, nearest & i64x2 multiply/shift", "simd", False,
     ["f64x2.promote_low_f32x4/sqrt/nearest", "i32x4.trunc_sat_f64x2_s_zero", "i64x2.mul/shr_u"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $c v128)
    (local.set $a (f64x2.promote_low_f32x4 (f32x4.convert_i32x4_s (v128.const i32x4 3 4 5 6))))
    (local.set $b (f64x2.sqrt (f64x2.add (f64x2.mul (local.get $a) (local.get $a)) (v128.const f64x2 16.0 9.0))))
    (local.set $c (i32x4.trunc_sat_f64x2_s_zero (f64x2.nearest (local.get $b))))
    (local.set $a (i64x2.mul (v128.const i64x2 7 11) (i64x2.splat (i64.const 13))))
    (i32.add
      (i32.add (i32x4.extract_lane 0 (local.get $c)) (i32x4.extract_lane 1 (local.get $c)))
      (i32.wrap_i64 (i64x2.extract_lane 1 (local.get $a))))
  )
)"""),

    # ── Wasm 3.0 Standardized (Phase 5) ───────────────────────────────────
    ("tail-call", "return-call", "Deep constant-stack tail recursion (200k frames) via direct return_call", "tail-call", False,
     ["return_call", "constant-stack deep TCO"],
     r"""(module
  (func $sum_tail (param $n i32) (param $acc i32) (result i32)
    (if (i32.eqz (local.get $n)) (then (return (local.get $acc))))
    (return_call $sum_tail (i32.sub (local.get $n) (i32.const 1)) (i32.add (local.get $acc) (i32.and (local.get $n) (i32.const 7))))
  )
  (func (export "test") (result i32)
    (call $sum_tail (i32.const 200000) (i32.const 0))
  )
)"""),

    ("tail-call", "return-call-indirect", "Deep mutual tail recursion (50k frames) via return_call_indirect", "tail-call", False,
     ["return_call_indirect", "mutual constant-stack TCO"],
     r"""(module
  (type $step (func (param i32 i32) (result i32)))
  (table 2 funcref)
  (elem (i32.const 0) $even $odd)
  (func $even (type $step)
    (if (i32.eqz (local.get 0)) (then (return (local.get 1))))
    (return_call_indirect (type $step) (i32.sub (local.get 0) (i32.const 1)) (i32.add (local.get 1) (i32.const 2)) (i32.const 1))
  )
  (func $odd (type $step)
    (if (i32.eqz (local.get 0)) (then (return (local.get 1))))
    (return_call_indirect (type $step) (i32.sub (local.get 0) (i32.const 1)) (i32.add (local.get 1) (i32.const 3)) (i32.const 0))
  )
  (func (export "test") (result i32)
    (call $even (i32.const 50000) (i32.const 0))
  )
)"""),

    ("extended-const", "global-const-expr", "i32/i64 add, sub, and mul in global constant initializers", "extended-const", False,
     ["i32.add/sub/mul global init", "i64.add/sub/mul global init"],
     r"""(module
  (global $g32 i32 (i32.add (i32.mul (i32.const 4) (i32.const 16)) (i32.sub (i32.const 10) (i32.const 2))))
  (global $g64 i64 (i64.add (i64.mul (i64.const 1000) (i64.const 25)) (i64.sub (i64.const 50) (i64.const 8))))
  (func (export "test") (result i32)
    (i32.add (global.get $g32) (i32.wrap_i64 (global.get $g64)))
  )
)"""),

    ("extended-const", "data-offset-expr", "Extended constant expression in active data segment offset", "extended-const", False,
     ["data offset extended const expr"],
     r"""(module
  (memory 1)
  (data (i32.add (i32.const 64) (i32.mul (i32.const 4) (i32.const 4))) "\2a\00\00\00")
  (func (export "test") (result i32)
    (i32.load (i32.const 80))
  )
)"""),

    ("extended-const", "elem-offset-expr", "Extended constant expression in active element segment offset", "extended-const", False,
     ["elem offset extended const expr"],
     r"""(module
  (table 16 funcref)
  (elem (i32.sub (i32.mul (i32.const 2) (i32.const 3)) (i32.const 1)) $f)
  (func $f (result i32) (i32.const 99))
  (func (export "test") (result i32)
    (call_indirect (result i32) (i32.const 5))
  )
)"""),

    ("multi-memory", "load-store-two-mems", "Indexed load/store and active data segments across two linear memories", "multi-memory", False,
     ["multiple memories", "load/store memidx", "data memidx"],
     r"""(module
  (memory $m0 1 2)
  (memory $m1 1 2)
  (data $m0 (i32.const 0) "\0a\00\00\00")
  (data $m1 (i32.const 0) "\14\00\00\00")
  (func (export "test") (result i32)
    (i32.store $m1 (i32.const 8) (i32.const 300))
    (i32.add (i32.load $m0 (i32.const 0)) (i32.add (i32.load $m1 (i32.const 0)) (i32.load $m1 (i32.const 8))))
  )
)"""),

    ("multi-memory", "size-grow-memidx", "Independent memory.size and memory.grow on secondary linear memory", "multi-memory", False,
     ["memory.size memidx", "memory.grow memidx"],
     r"""(module
  (memory $m0 1 2)
  (memory $m1 1 4)
  (func (export "test") (result i32)
    (local $old i32)
    (local.set $old (memory.grow $m1 (i32.const 2)))
    (i32.store $m1 (i32.const 65540) (i32.const 77))
    (i32.add
      (i32.add (memory.size $m0) (i32.mul (local.get $old) (i32.const 10)))
      (i32.add (memory.size $m1) (i32.load $m1 (i32.const 65540))))
  )
)"""),

    ("multi-memory", "cross-memory-copy-fill", "memory.fill on secondary memory and cross-memory memory.copy", "multi-memory,bulk-memory", False,
     ["memory.fill memidx", "memory.copy dst src"],
     r"""(module
  (memory $m0 1)
  (memory $m1 1)
  (func (export "test") (result i32)
    (memory.fill $m1 (i32.const 16) (i32.const 0x07) (i32.const 8))
    (memory.copy $m0 $m1 (i32.const 32) (i32.const 16) (i32.const 8))
    (i32.add (i32.load8_u $m0 (i32.const 32)) (i32.load8_u $m0 (i32.const 39)))
  )
)"""),

    ("relaxed-simd", "relaxed-swizzle-laneselect", "i8x16.relaxed_swizzle and i32x4.relaxed_laneselect on deterministic inputs", "relaxed-simd", False,
     ["i8x16.relaxed_swizzle", "i32x4.relaxed_laneselect"],
     r"""(module
  (func (export "test") (result i32)
    (local $v v128) (local $acc i32)
    (local.set $v (i8x16.relaxed_swizzle
      (v128.const i8x16 10 20 30 40 50 60 70 80 90 100 110 120 1 2 3 4)
      (v128.const i8x16 3 2 1 0 7 6 5 4 11 10 9 8 15 14 13 12)))
    (local.set $acc (i8x16.extract_lane_u 0 (local.get $v)))
    (local.set $v (i32x4.relaxed_laneselect (v128.const i32x4 11 22 33 44) (v128.const i32x4 55 66 77 88) (v128.const i32x4 -1 0 -1 0)))
    (i32.add (local.get $acc) (i32.add (i32x4.extract_lane 0 (local.get $v)) (i32x4.extract_lane 1 (local.get $v))))
  )
)"""),

    ("relaxed-simd", "relaxed-trunc", "i32x4.relaxed_trunc_f32x4_s/u and f64x2_s_zero on exact integer floats", "relaxed-simd", False,
     ["i32x4.relaxed_trunc_f32x4_s/u", "i32x4.relaxed_trunc_f64x2_s_zero"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $c v128)
    (local.set $a (i32x4.relaxed_trunc_f32x4_s (v128.const f32x4 10.0 -20.0 30.0 40.0)))
    (local.set $b (i32x4.relaxed_trunc_f32x4_u (v128.const f32x4 5.0 6.0 7.0 8.0)))
    (local.set $c (i32x4.relaxed_trunc_f64x2_s_zero (v128.const f64x2 14.0 25.0)))
    (i32.add
      (i32.add (i32x4.extract_lane 1 (local.get $a)) (i32x4.extract_lane 2 (local.get $b)))
      (i32x4.extract_lane 0 (local.get $c)))
  )
)"""),

    ("relaxed-simd", "relaxed-fma-minmax", "f32x4/f64x2 relaxed_madd, relaxed_nmadd, and relaxed_min/max", "relaxed-simd", False,
     ["f32x4.relaxed_madd/nmadd", "f64x2.relaxed_madd", "f32x4.relaxed_min/max"],
     r"""(module
  (func (export "test") (result i32)
    (local $v v128) (local $acc i32)
    (local.set $v (f32x4.relaxed_madd (v128.const f32x4 2.0 3.0 4.0 5.0) (v128.const f32x4 4.0 5.0 6.0 7.0) (v128.const f32x4 1.0 1.0 1.0 1.0)))
    (local.set $v (f32x4.relaxed_nmadd (v128.const f32x4 1.0 1.0 1.0 1.0) (v128.const f32x4 2.0 2.0 2.0 2.0) (local.get $v)))
    (local.set $acc (i32x4.extract_lane 0 (i32x4.relaxed_trunc_f32x4_u (local.get $v))))
    (local.set $v (f64x2.relaxed_madd (v128.const f64x2 3.0 5.0) (v128.const f64x2 4.0 6.0) (v128.const f64x2 2.0 2.0)))
    (local.set $acc (i32.add (local.get $acc) (i32x4.extract_lane 0 (i32x4.relaxed_trunc_f64x2_s_zero (local.get $v)))))
    (local.set $v (f32x4.relaxed_min (v128.const f32x4 5.0 2.0 8.0 1.0) (v128.const f32x4 3.0 4.0 6.0 9.0)))
    (i32.add (local.get $acc) (i32x4.extract_lane 0 (i32x4.relaxed_trunc_f32x4_s (local.get $v))))
  )
)"""),

    ("relaxed-simd", "relaxed-dot", "i16x8.relaxed_dot_i8x16_i7x16_s and i32x4.relaxed_dot_i8x16_i7x16_add_s", "relaxed-simd", False,
     ["i16x8.relaxed_dot_i8x16_i7x16_s", "i32x4.relaxed_dot_i8x16_i7x16_add_s"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128)
    (local.set $a (i16x8.relaxed_dot_i8x16_i7x16_s (i8x16.splat (i32.const 3)) (i8x16.splat (i32.const 4))))
    (local.set $b (i32x4.relaxed_dot_i8x16_i7x16_add_s (i8x16.splat (i32.const 2)) (i8x16.splat (i32.const 5)) (i32x4.splat (i32.const 10))))
    (i32.add (i16x8.extract_lane_s 0 (local.get $a)) (i32x4.extract_lane 0 (local.get $b)))
  )
)"""),

    ("typed-function-references", "call-ref", "Typed function references (ref $fn), call_ref, and ref.as_non_null", "function-references", False,
     ["(ref $fn)", "call_ref", "ref.as_non_null"],
     r"""(module
  (type $fn (func (param i32) (result i32)))
  (elem declare func $inc)
  (func $inc (type $fn) (i32.add (local.get 0) (i32.const 1)))
  (func (export "test") (result i32)
    (local $r (ref null $fn))
    (local.set $r (ref.func $inc))
    (call_ref $fn (i32.const 41) (ref.as_non_null (local.get $r)))
  )
)"""),

    ("typed-function-references", "return-call-ref", "Tail call through a typed function reference via return_call_ref", "function-references,tail-call", False,
     ["return_call_ref"],
     r"""(module
  (type $fn (func (param i32) (result i32)))
  (elem declare func $dbl)
  (func $dbl (type $fn) (i32.mul (local.get 0) (i32.const 2)))
  (func $apply (param $f (ref $fn)) (param $x i32) (result i32)
    (return_call_ref $fn (local.get $x) (local.get $f))
  )
  (func (export "test") (result i32)
    (call $apply (ref.func $dbl) (i32.const 27))
  )
)"""),

    ("typed-function-references", "br-on-null-non-null", "Control flow narrowing with br_on_null and br_on_non_null", "function-references", False,
     ["br_on_null", "br_on_non_null"],
     r"""(module
  (type $fn (func (param i32) (result i32)))
  (elem declare func $inc $dbl)
  (func $inc (type $fn) (i32.add (local.get 0) (i32.const 1)))
  (func $dbl (type $fn) (i32.mul (local.get 0) (i32.const 2)))
  (func $maybe_call (param $f (ref null $fn)) (param $x i32) (result i32)
    (block $is_null
      (return (call_ref $fn (local.get $x) (br_on_null $is_null (local.get $f))))
    )
    (i32.const 100)
  )
  (func (export "test") (result i32)
    (i32.add
      (call $maybe_call (ref.null $fn) (i32.const 5))
      (call_ref $fn (i32.const 7)
        (block $non_null (result (ref $fn))
          (br_on_non_null $non_null (block (result (ref null $fn)) (ref.func $dbl)))
          (ref.func $inc)
        )
      ))
  )
)"""),

    ("gc", "structs-packed", "WasmGC structs with mutable fields and packed i8/i16 sign/zero extensions", "gc", False,
     ["struct.new", "struct.new_default", "struct.get/get_s/get_u/set"],
     r"""(module
  (type $pt (struct (field $x (mut i32)) (field $tag i8) (field $half i16)))
  (func (export "test") (result i32)
    (local $p (ref $pt)) (local $z (ref $pt))
    (local.set $p (struct.new $pt (i32.const 10) (i32.const -5) (i32.const 300)))
    (local.set $z (struct.new_default $pt))
    (struct.set $pt $x (local.get $p) (i32.add (struct.get $pt $x (local.get $p)) (i32.const 32)))
    (i32.add
      (i32.add (struct.get $pt $x (local.get $p)) (struct.get_s $pt $tag (local.get $p)))
      (i32.add (struct.get_u $pt $half (local.get $p)) (struct.get $pt $x (local.get $z))))
  )
)"""),

    ("gc", "arrays-ops", "WasmGC arrays: new_fixed, new_default, new_data, fill, copy, len & get/set", "gc", False,
     ["array.new_fixed/default/data", "array.fill/copy/len/get/get_u"],
     r"""(module
  (type $arr (array (mut i32)))
  (type $bytes (array (mut i8)))
  (data $d "\01\02\03\04\05\06\07\08")
  (func (export "test") (result i32)
    (local $a (ref $arr)) (local $b (ref $arr)) (local $bs (ref $bytes))
    (local.set $a (array.new_fixed $arr 4 (i32.const 1) (i32.const 2) (i32.const 3) (i32.const 4)))
    (local.set $b (array.new_default $arr (i32.const 6)))
    (array.fill $arr (local.get $b) (i32.const 0) (i32.const 10) (i32.const 6))
    (array.copy $arr $arr (local.get $b) (i32.const 1) (local.get $a) (i32.const 0) (i32.const 4))
    (local.set $bs (array.new_data $bytes $d (i32.const 0) (i32.const 8)))
    (i32.add (array.len (local.get $b))
      (i32.add (array.get $arr (local.get $b) (i32.const 3))
        (array.get_u $bytes (local.get $bs) (i32.const 7))))
  )
)"""),

    ("gc", "i31-and-ref-eq", "WasmGC i31ref (ref.i31, i31.get_s, i31.get_u) and ref.eq identity checks", "gc", False,
     ["ref.i31", "i31.get_s", "i31.get_u", "ref.eq"],
     r"""(module
  (type $box (struct (field i32)))
  (func (export "test") (result i32)
    (local $a eqref) (local $b eqref) (local $i (ref i31))
    (local.set $a (struct.new $box (i32.const 1)))
    (local.set $b (struct.new $box (i32.const 1)))
    (local.set $i (ref.i31 (i32.const -7)))
    (i32.add
      (i32.add (i32.mul (ref.eq (local.get $a) (local.get $a)) (i32.const 100))
               (i32.mul (i32.eqz (ref.eq (local.get $a) (local.get $b))) (i32.const 10)))
      (i32.add (i31.get_s (local.get $i)) (i32.and (i31.get_u (local.get $i)) (i32.const 0xff))))
  )
)"""),

    ("gc", "subtypes-and-casts", "WasmGC rec groups, subtyping, positive & negative ref.test, ref.cast & br_on_cast", "gc", False,
     ["rec", "sub/sub final", "ref.test true & false", "ref.cast", "br_on_cast"],
     r"""(module
  (rec
    (type $base (sub (struct (field i32))))
    (type $sub1 (sub final $base (struct (field i32) (field i32))))
    (type $sub2 (sub final $base (struct (field i32) (field i64))))
  )
  (func (export "test") (result i32)
    (local $a anyref) (local $c anyref) (local $acc i32)
    (local.set $a (struct.new $sub1 (i32.const 11) (i32.const 29)))
    (local.set $c (struct.new $sub2 (i32.const 5) (i64.const 99)))
    (local.set $acc (ref.test (ref $base) (local.get $a)))
    (local.set $acc (i32.add (local.get $acc) (i32.mul (i32.eqz (ref.test (ref $sub1) (local.get $c))) (i32.const 10))))
    (local.set $acc (i32.add (local.get $acc) (struct.get $sub1 1 (ref.cast (ref $sub1) (local.get $a)))))
    (i32.add (local.get $acc)
      (block $matched (result i32)
        (drop (block $cast_ok (result (ref $sub1))
          (drop (br_on_cast $cast_ok anyref (ref $sub1) (local.get $a)))
          (br $matched (i32.const 0))
        ))
        (i32.const 100)
      ))
  )
)"""),

    ("gc", "cast-fail-trap", "WasmGC invalid ref.cast between incompatible sibling subtypes must trap", "gc", True,
     ["ref.cast failure trap"],
     r"""(module
  (rec
    (type $base (sub (struct (field i32))))
    (type $sub1 (sub final $base (struct (field i32) (field i32))))
    (type $sub2 (sub final $base (struct (field i32) (field i64))))
  )
  (func (export "sanity") (result i32)
    (struct.get $sub1 1 (struct.new $sub1 (i32.const 7) (i32.const 12345)))
  )
  (func (export "test") (result i32)
    (local $x anyref)
    (local.set $x (struct.new $sub2 (i32.const 1) (i64.const 2)))
    (struct.get $sub1 1 (ref.cast (ref $sub1) (local.get $x)))
  )
)"""),

    ("memory64", "mem64-load-store-grow", "64-bit linear memory load/store, active data, memory.size & memory.grow", "memory64", False,
     ["memory i64", "i64 load/store", "memory.size/grow i64", "i64 data offset"],
     r"""(module
  (memory i64 1 4)
  (data (i64.const 16) "\2a\00\00\00")
  (func (export "test") (result i32)
    (local $old i64)
    (local.set $old (memory.grow (i64.const 1)))
    (i32.store (i64.const 65544) (i32.const 200))
    (i32.add
      (i32.load (i64.const 16))
      (i32.add (i32.wrap_i64 (local.get $old))
        (i32.add (i32.wrap_i64 (memory.size)) (i32.load (i64.const 65544)))))
  )
)"""),

    ("memory64", "mem64-bulk-ops", "64-bit memory.fill and memory.copy with i64 addresses and lengths", "memory64,bulk-memory", False,
     ["memory.fill i64", "memory.copy i64"],
     r"""(module
  (memory i64 1)
  (func (export "test") (result i32)
    (memory.fill (i64.const 64) (i32.const 0x05) (i64.const 16))
    (memory.copy (i64.const 96) (i64.const 64) (i64.const 16))
    (i32.add (i32.load8_u (i64.const 96)) (i32.load8_u (i64.const 111)))
  )
)"""),

    ("memory64", "table64-ops", "64-bit table indexing: table i64, table.grow/size & call_indirect i64", "memory64,reference-types", False,
     ["table i64", "table.size/grow i64", "call_indirect i64"],
     r"""(module
  (type $fn (func (result i32)))
  (table i64 2 funcref)
  (elem (i64.const 0) $f1 $f2)
  (func $f1 (type $fn) (i32.const 13))
  (func $f2 (type $fn) (i32.const 29))
  (func (export "test") (result i32)
    (local $old i64)
    (local.set $old (table.grow (ref.func $f2) (i64.const 2)))
    (i32.add
      (i32.add (call_indirect (type $fn) (i64.const 0)) (call_indirect (type $fn) (i64.const 3)))
      (i32.wrap_i64 (i64.add (local.get $old) (table.size))))
  )
)"""),

    ("memory64", "mem64-high-bits-trap", "64-bit memory bounds check must not truncate high 32 bits (0x1_0000_0000 traps)", "memory64", True,
     ["i64 out-of-bounds >4GiB trap"],
     r"""(module
  (memory i64 1 2)
  (func (export "sanity") (result i32)
    (i32.store (i64.const 0) (i32.const 12345))
    (i32.load (i64.const 0))
  )
  (func (export "test") (result i32)
    (i32.load (i64.const 0x100000000))
  )
)"""),

    ("exceptions", "catch-tag", "Wasm 3.0 exception handling: tag, throw across call frame & try_table catch", "exceptions", False,
     ["tag", "throw", "try_table catch"],
     r"""(module
  (tag $e1 (param i32))
  (func $throw_e1 (param i32) (throw $e1 (local.get 0)))
  (func (export "test") (result i32)
    (block $c1 (result i32)
      (try_table (result i32) (catch $e1 $c1)
        (call $throw_e1 (i32.const 17))
        (i32.const 0)
      )
    )
  )
)"""),

    ("exceptions", "tag-discrimination", "Nested try_table unwinds unmatched tag $e2 past inner catch $e1 to outer catch $e2", "exceptions", False,
     ["tag discrimination", "multi-frame unwinding"],
     r"""(module
  (tag $e1 (param i32))
  (tag $e2 (param i32))
  (func $throw_e2 (param i32) (throw $e2 (local.get 0)))
  (func (export "test") (result i32)
    (block $c2 (result i32)
      (try_table (result i32) (catch $e2 $c2)
        (block $wrong (result i32)
          (try_table (result i32) (catch $e1 $wrong)
            (call $throw_e2 (i32.const 31))
            (i32.const 0)
          )
        )
      )
    )
  )
)"""),

    ("exceptions", "catch-all", "Wasm 3.0 try_table catch_all handler", "exceptions", False,
     ["try_table catch_all"],
     r"""(module
  (tag $e2 (param i32))
  (func (export "test") (result i32)
    (block $ca (result i32)
      (block $caught_all
        (try_table (catch_all $caught_all)
          (throw $e2 (i32.const 99))
        )
        (br $ca (i32.const 0))
      )
      (i32.const 25)
    )
  )
)"""),

    ("exceptions", "catch-ref-throw-ref", "Wasm 3.0 exnref capture via catch_ref and rethrow via throw_ref", "exceptions", False,
     ["exnref", "catch_ref", "throw_ref"],
     r"""(module
  (tag $e1 (param i32))
  (func (export "test") (result i32)
    (block $re (result i32)
      (try_table (catch $e1 $re)
        (block $cap (result i32 exnref)
          (try_table (catch_ref $e1 $cap)
            (throw $e1 (i32.const 58))
          )
          (br $re (i32.const 0))
        )
        (throw_ref)
      )
      (i32.const 0)
    )
  )
)"""),

    # ── Active Proposals (Phase 3–4 & Inactive) ───────────────────────────
    ("threads", "atomic-i32-rmw", "Shared memory with i32.atomic load/store and add/sub/and/or/xor/xchg RMW ops", "threads", False,
     ["shared memory", "i32.atomic.load/store/rmw.*"],
     r"""(module
  (memory 1 2 shared)
  (func (export "test") (result i32)
    (local $acc i32)
    (i32.atomic.store (i32.const 0) (i32.const 10))
    (local.set $acc (i32.atomic.rmw.add (i32.const 0) (i32.const 5)))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.sub (i32.const 0) (i32.const 3))))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.or (i32.const 0) (i32.const 0x10))))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.and (i32.const 0) (i32.const 0x1f))))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.xor (i32.const 0) (i32.const 0x05))))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.xchg (i32.const 0) (i32.const 42))))
    (i32.add (local.get $acc) (i32.atomic.load (i32.const 0)))
  )
)"""),

    ("threads", "atomic-cmpxchg", "Atomic cmpxchg (hit & miss) and sub-word i32.atomic.rmw8_u ops", "threads", False,
     ["i32.atomic.rmw.cmpxchg", "i32.atomic.store8/rmw8.add_u"],
     r"""(module
  (memory 1 2 shared)
  (func (export "test") (result i32)
    (local $acc i32)
    (i32.atomic.store (i32.const 0) (i32.const 42))
    ;; Miss: expected 1 != 42 -> leaves 42 untouched
    (local.set $acc (i32.atomic.rmw.cmpxchg (i32.const 0) (i32.const 1) (i32.const 777)))
    ;; Hit: expected 42 == 42 -> stores 99
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.cmpxchg (i32.const 0) (i32.const 42) (i32.const 99))))
    (i32.atomic.store8 (i32.const 16) (i32.const 7))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw8.add_u (i32.const 16) (i32.const 3))))
    (i32.add (local.get $acc) (i32.atomic.load (i32.const 0)))
  )
)"""),

    ("threads", "atomic-i64-fence", "i64 atomic load/store/RMW and atomic.fence", "threads", False,
     ["i64.atomic.load/store/rmw.add", "atomic.fence"],
     r"""(module
  (memory 1 2 shared)
  (func (export "test") (result i32)
    (local $v64 i64)
    (i64.atomic.store (i32.const 32) (i64.const 1000))
    (local.set $v64 (i64.atomic.rmw.add (i32.const 32) (i64.const 234)))
    (atomic.fence)
    (i32.wrap_i64 (i64.add (local.get $v64) (i64.atomic.load (i32.const 32))))
  )
)"""),

    ("threads", "atomic-wait-notify", "memory.atomic.notify, non-blocking wait32 (not-equal=1) & wait64 (timed-out=2)", "threads", False,
     ["memory.atomic.notify", "memory.atomic.wait32", "memory.atomic.wait64"],
     r"""(module
  (memory 1 2 shared)
  (func (export "test") (result i32)
    (local $acc i32)
    (i32.atomic.store (i32.const 0) (i32.const 99))
    (i64.atomic.store (i32.const 32) (i64.const 1234))
    (local.set $acc (memory.atomic.notify (i32.const 0) (i32.const 1)))
    (local.set $acc (i32.add (local.get $acc) (i32.mul (memory.atomic.wait32 (i32.const 0) (i32.const 123) (i64.const 0)) (i32.const 10))))
    (i32.add (local.get $acc) (memory.atomic.wait64 (i32.const 32) (i64.const 1234) (i64.const 0)))
  )
)"""),

    ("wide-arithmetic", "add128", "Wide Arithmetic i64.add128 with carry propagation out of low 64 bits", "wide-arithmetic", False,
     ["i64.add128"],
     r"""(module
  (func (export "test") (result i32)
    (local $lo i64) (local $hi i64)
    (i64.add128 (i64.const -1) (i64.const 1) (i64.const 2) (i64.const 3))
    (local.set $hi) (local.set $lo)
    (i32.add (i32.wrap_i64 (local.get $lo)) (i32.mul (i32.wrap_i64 (local.get $hi)) (i32.const 100)))
  )
)"""),

    ("wide-arithmetic", "sub128", "Wide Arithmetic i64.sub128 with borrow across the 64-bit boundary", "wide-arithmetic", False,
     ["i64.sub128"],
     r"""(module
  (func (export "test") (result i32)
    (local $lo i64) (local $hi i64)
    (i64.sub128 (i64.const 0) (i64.const 5) (i64.const 1) (i64.const 2))
    (local.set $hi) (local.set $lo)
    (i32.xor (i32.wrap_i64 (local.get $lo)) (i32.wrap_i64 (local.get $hi)))
  )
)"""),

    ("wide-arithmetic", "mul-wide", "Wide Arithmetic i64.mul_wide_u and i64.mul_wide_s full 128-bit products", "wide-arithmetic", False,
     ["i64.mul_wide_u", "i64.mul_wide_s"],
     r"""(module
  (func (export "test") (result i32)
    (local $lo i64) (local $hi i64) (local $acc i64)
    (i64.mul_wide_u (i64.const 0x100000000) (i64.const 0x200000003))
    (local.set $hi) (local.set $lo)
    (local.set $acc (i64.xor (local.get $lo) (local.get $hi)))
    (i64.mul_wide_s (i64.const -1000000000000) (i64.const 1000000000000))
    (local.set $hi) (local.set $lo)
    (local.set $acc (i64.xor (local.get $acc) (i64.xor (local.get $lo) (local.get $hi))))
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)"""),

    ("custom-page-sizes", "page-size-1-grow", "Custom page size memory (pagesize 1): load, store, size & grow", "custom-page-sizes", False,
     ["(memory (pagesize 1) ...)", "memory.size", "memory.grow"],
     r"""(module
  (memory 64 128 (pagesize 1))
  (func (export "test") (result i32)
    (local $old i32)
    (i32.store (i32.const 0) (i32.const 1234))
    (local.set $old (memory.grow (i32.const 16)))
    (i32.store (i32.const 72) (i32.const 56))
    (i32.add (i32.add (local.get $old) (memory.size)) (i32.add (i32.load (i32.const 0)) (i32.load (i32.const 72))))
  )
)"""),

    ("custom-page-sizes", "page-size-1-bounds-trap", "Custom page size (pagesize 1) enforces 1-byte page bounds (offset 64 traps)", "custom-page-sizes", True,
     ["(memory 64 64 (pagesize 1)) strict bounds trap"],
     r"""(module
  (memory 64 64 (pagesize 1))
  (func (export "sanity") (result i32)
    (i32.store (i32.const 0) (i32.const 12345))
    (i32.load (i32.const 0))
  )
  (func (export "test") (result i32)
    (i32.load8_u (i32.const 64))
  )
)"""),

    ("legacy-exceptions", "try-catch", "Legacy Phase-3 exception handling: try, catch $e1, and throw", "legacy-exceptions", False,
     ["try", "catch", "throw"],
     r"""(module
  (tag $e1 (param i32))
  (func (export "test") (result i32)
    try (result i32)
      i32.const 30
      throw $e1
    catch $e1
    end
  )
)"""),

    ("legacy-exceptions", "rethrow", "Legacy Phase-3 exception handling: nested try with rethrow 0", "legacy-exceptions", False,
     ["try", "rethrow"],
     r"""(module
  (tag $e1 (param i32))
  (func (export "test") (result i32)
    try (result i32)
      try
        i32.const 12
        throw $e1
      catch $e1
        drop
        rethrow 0
      end
      i32.const 0
    catch $e1
    end
  )
)"""),

    ("legacy-exceptions", "catch-all", "Legacy Phase-3 exception handling: try with catch_all", "legacy-exceptions", False,
     ["try", "catch_all"],
     r"""(module
  (tag $e2 (param i32))
  (func (export "test") (result i32)
    try (result i32)
      i32.const 99
      throw $e2
    catch_all
      i32.const 5
    end
  )
)"""),

    ("stack-switching", "cont-suspend-resume", "Stack switching: typed continuations with cont.new, suspend & resume loop", "stack-switching,function-references", False,
     ["(type (cont $fn))", "cont.new", "suspend", "resume", "on $tag"],
     r"""(module
  (type $fn (func (result i32)))
  (type $ct (cont $fn))
  (tag $yield (param i32))
  (elem declare func $worker)
  (func $worker (type $fn)
    (suspend $yield (i32.const 10))
    (suspend $yield (i32.const 20))
    (i32.const 12)
  )
  (func (export "test") (result i32)
    (local $c (ref null $ct))
    (local $v i32) (local $sum i32)
    (local.set $c (cont.new $ct (ref.func $worker)))
    (loop $L
      (block $on_yield (result i32 (ref $ct))
        (return (i32.add (local.get $sum) (resume $ct (on $yield $on_yield) (local.get $c))))
      )
      (local.set $c)
      (local.set $v)
      (local.set $sum (i32.add (local.get $sum) (local.get $v)))
      (br $L)
    )
    (local.get $sum)
  )
)"""),

    ("stack-switching", "cont-return-direct", "Stack switching: cont.new and resume returning directly without suspending", "stack-switching,function-references", False,
     ["(type (cont $fn))", "cont.new", "resume direct return"],
     r"""(module
  (type $fn (func (result i32)))
  (type $ct (cont $fn))
  (elem declare func $direct)
  (func $direct (type $fn) (i32.const 77))
  (func (export "test") (result i32)
    (resume $ct (cont.new $ct (ref.func $direct)))
  )
)"""),

    # ── Additional Official Spec-Suite Coverage Tests ─────────────────────
    ("multi-value", "br-table-multi-value", "br_table and early br unwinding stack values into multi-value block results", "multi-value", False,
     ["br_table multi-value", "br stack unwinding"],
     r"""(module
  (func (export "test") (result i32)
    (block $b1 (result i32 i32)
      (block $b0 (result i32 i32)
        (i32.const 999) ;; extra value unwound by br_table
        (i32.const 14)
        (i32.const 28)
        (br_table $b0 $b1 (i32.const 1))
      )
      (drop) (drop)
      (i32.const 1) (i32.const 2)
    )
    (i32.add)
  )
)"""),

    ("multi-value", "call-indirect-multi-value", "call_indirect with multi-value parameters and multi-value results", "multi-value", False,
     ["call_indirect multi-value params & results"],
     r"""(module
  (type $mv (func (param i32 i32) (result i32 i32)))
  (table 2 funcref)
  (elem (i32.const 0) $swap_add $diff_mul)
  (func $swap_add (type $mv) (param $a i32) (param $b i32) (result i32 i32)
    (i32.add (local.get $a) (local.get $b))
    (i32.sub (local.get $b) (local.get $a))
  )
  (func $diff_mul (type $mv) (param $a i32) (param $b i32) (result i32 i32)
    (i32.mul (local.get $a) (local.get $b))
    (i32.add (local.get $a) (i32.const 5))
  )
  (func (export "test") (result i32)
    (call_indirect (type $mv) (i32.const 3) (i32.const 10) (i32.const 0))
    (call_indirect (type $mv) (i32.const 1))
    (i32.add)
  )
)"""),

    ("bulk-memory", "memory-oob-trap", "Zero-length out-of-bounds memory.fill traps per bulk-memory spec", "bulk-memory", True,
     ["memory.fill OOB zero-length trap"],
     r"""(module
  (memory 1 1)
  (func (export "sanity") (result i32)
    (memory.fill (i32.const 0) (i32.const 0x39) (i32.const 4))
    (i32.add (i32.const 12288) (i32.load8_u (i32.const 3)))
  )
  (func (export "test") (result i32)
    (memory.fill (i32.const 65537) (i32.const 0) (i32.const 0))
    (i32.const 0)
  )
)"""),

    ("bulk-memory", "table-drop-oob-trap", "table.init with non-zero length after elem.drop traps (zero-length succeeds)", "bulk-memory", True,
     ["elem.drop", "table.init post-drop trap"],
     r"""(module
  (table 4 funcref)
  (elem $e func $f)
  (func $f (result i32) (i32.const 12345))
  (func (export "sanity") (result i32)
    (table.init $e (i32.const 0) (i32.const 0) (i32.const 1))
    (elem.drop $e)
    ;; zero-length init after drop MUST succeed per spec
    (table.init $e (i32.const 0) (i32.const 0) (i32.const 0))
    (call_indirect (result i32) (i32.const 0))
  )
  (func (export "test") (result i32)
    (elem.drop $e)
    (table.init $e (i32.const 0) (i32.const 0) (i32.const 1))
    (i32.const 0)
  )
)"""),

    ("reference-types", "table-grow-limit-oob", "table.grow exceeding max returns -1 without trapping; table.size stays unchanged", "reference-types", False,
     ["table.grow max limit -1", "table.size"],
     r"""(module
  (table $t 2 4 funcref)
  (func (export "test") (result i32)
    (local $r1 i32) (local $r2 i32)
    (local.set $r1 (table.grow $t (ref.null func) (i32.const 2)))
    (local.set $r2 (table.grow $t (ref.null func) (i32.const 1)))
    (i32.add (i32.mul (local.get $r1) (i32.const 100)) (i32.add (i32.mul (table.size $t) (i32.const 10)) (i32.eq (local.get $r2) (i32.const -1))))
  )
)"""),

    ("reference-types", "call-indirect-multi-table", "call_indirect targeting non-zero table index + cross-table table.copy", "reference-types", False,
     ["multiple tables", "table.copy $dst $src", "call_indirect $t1"],
     r"""(module
  (type $fn (func (result i32)))
  (table $t0 4 funcref)
  (table $t1 4 funcref)
  (elem (table $t0) (i32.const 0) func $f1 $f2)
  (func $f1 (type $fn) (i32.const 31))
  (func $f2 (type $fn) (i32.const 47))
  (func (export "test") (result i32)
    (table.copy $t1 $t0 (i32.const 1) (i32.const 0) (i32.const 2))
    (i32.add (call_indirect $t1 (type $fn) (i32.const 1)) (call_indirect $t1 (type $fn) (i32.const 2)))
  )
)"""),

    ("simd", "v128-load-extend-splat", "SIMD load_extend (8x8, 16x4, 32x2 s/u), load32_zero, load16/32/64_splat & 8/16/64 lane load/store", "simd", False,
     ["v128.load8x8_s/u", "v128.load16x4_s/u", "v128.load32x2_s/u", "v128.load32_zero", "v128.load16/32/64_splat", "v128.load/store8/16/64_lane"],
     r"""(module
  (memory 1)
  (data (i32.const 0) "\fe\02\fc\04\fa\06\f8\08\10\20\30\40\50\60\70\80")
  (func (export "test") (result i32)
    (local $v v128) (local $acc i32)
    (local.set $v (i16x8.add (v128.load8x8_s (i32.const 0)) (v128.load8x8_u (i32.const 0))))
    (local.set $acc (i16x8.extract_lane_s 0 (local.get $v)))
    (local.set $v (i32x4.add (v128.load16x4_s (i32.const 0)) (v128.load16x4_u (i32.const 0))))
    (local.set $acc (i32.xor (local.get $acc) (i32x4.extract_lane 1 (local.get $v))))
    (local.set $v (i64x2.add (v128.load32x2_s (i32.const 0)) (v128.load32x2_u (i32.const 0))))
    (local.set $acc (i32.xor (local.get $acc) (i32.wrap_i64 (i64x2.extract_lane 0 (local.get $v)))))
    (local.set $v (v128.load32_zero (i32.const 8)))
    (local.set $v (v128.load8_lane 4 (i32.const 1) (local.get $v)))
    (local.set $v (v128.load16_lane 3 (i32.const 2) (local.get $v)))
    (local.set $v (v128.load64_lane 1 (i32.const 8) (local.get $v)))
    (v128.store8_lane 4 (i32.const 64) (local.get $v))
    (v128.store32_lane 0 (i32.const 68) (v128.load16_splat (i32.const 2)))
    (v128.store64_lane 1 (i32.const 72) (v128.load64_splat (i32.const 0)))
    (i32.xor (local.get $acc) (i32.add (i32.load8_u (i32.const 64)) (i32.xor (i32.load (i32.const 68)) (i32.load (i32.const 72)))))
  )
)"""),

    ("simd", "int-shifts-and-cmp", "SIMD shifts (shl/shr_s/shr_u) and comparisons across i8x16, i16x8, i32x4, i64x2", "simd", False,
     ["i8x16/i16x8/i32x4/i64x2 shl/shr_s/shr_u", "int SIMD comparisons", "i64x2.bitmask/all_true"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $acc i32)
    (local.set $a (i8x16.shr_s (i8x16.shl (v128.const i8x16 -5 7 -13 19 1 2 3 4 5 6 7 8 9 10 11 12) (i32.const 2)) (i32.const 1)))
    (local.set $acc (i8x16.bitmask (i8x16.lt_s (local.get $a) (i8x16.splat (i32.const 0)))))
    (local.set $b (i16x8.shr_u (i16x8.shl (v128.const i16x8 -100 200 -300 400 500 -600 700 -800) (i32.const 3)) (i32.const 2)))
    (local.set $acc (i32.xor (local.get $acc) (i16x8.bitmask (i16x8.ge_u (local.get $b) (i16x8.splat (i32.const 1000))))))
    (local.set $a (i32x4.shr_s (i32x4.shl (v128.const i32x4 -10 20 -30 40) (i32.const 4)) (i32.const 2)))
    (local.set $acc (i32.xor (local.get $acc) (i32x4.bitmask (i32x4.le_s (local.get $a) (i32x4.splat (i32.const 0))))))
    (local.set $b (i64x2.shr_u (i64x2.shl (v128.const i64x2 -1 42) (i32.const 5)) (i32.const 3)))
    (i32.add (local.get $acc) (i32.add (i64x2.bitmask (i64x2.gt_s (local.get $b) (i64x2.splat (i64.const 10)))) (i64x2.all_true (local.get $b))))
  )
)"""),

    ("simd", "i8x16-i16x8-arith", "SIMD i8x16 popcnt/abs/neg/min/max/sat/narrow & i16x8 abs/neg/min/max/mul/avgr/extend/extmul_high", "simd", False,
     ["i8x16.popcnt/abs/neg/min_s/max_u/add_sat_s/sub_sat_s/u", "i8x16.narrow_i16x8_s/u", "i16x8.abs/neg/min_s/max_u/mul/avgr_u/extend_low/high"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $acc i32)
    (local.set $a (v128.const i8x16 -128 -5 0 7 15 127 -1 42 1 2 3 4 5 6 7 8))
    (local.set $b (i8x16.popcnt (i8x16.abs (local.get $a))))
    (local.set $b (i8x16.sub_sat_s (i8x16.max_u (local.get $b) (i8x16.splat (i32.const 2))) (i8x16.neg (v128.const i8x16 1 2 3 4 5 6 7 8 1 2 3 4 5 6 7 8))))
    (local.set $acc (i8x16.extract_lane_s 0 (local.get $b)))
    (local.set $a (i16x8.mul (i16x8.extend_low_i8x16_s (local.get $a)) (i16x8.extend_high_i8x16_u (local.get $b))))
    (local.set $a (i16x8.avgr_u (i16x8.abs (local.get $a)) (i16x8.max_u (i16x8.sub_sat_u (local.get $a) (i16x8.splat (i32.const 10))) (i16x8.splat (i32.const 5)))))
    (local.set $b (i16x8.extmul_high_i8x16_s (i8x16.narrow_i16x8_s (local.get $a) (local.get $a)) (i8x16.narrow_i16x8_u (local.get $a) (local.get $a))))
    (i32.xor (local.get $acc) (i16x8.extract_lane_s 1 (i16x8.min_s (local.get $a) (i16x8.neg (local.get $b)))))
  )
)"""),

    ("simd", "i32x4-i64x2-arith-extmul", "SIMD i32x4 abs/neg/min/max/mul/extend/extadd_pairwise/extmul & i64x2 abs/neg/extend/extmul", "simd", False,
     ["i32x4.abs/neg/min_s/max_u/mul/extend/extadd_pairwise/extmul", "i64x2.abs/neg/extend/extmul"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $acc i32)
    (local.set $a (i32x4.extadd_pairwise_i16x8_s (v128.const i16x8 -10 30 -50 70 100 -20 40 60)))
    (local.set $b (i32x4.extmul_high_i16x8_u (v128.const i16x8 1 2 3 4 5 6 7 8) (v128.const i16x8 2 3 4 5 6 7 8 9)))
    (local.set $a (i32x4.mul (i32x4.abs (local.get $a)) (i32x4.min_s (i32x4.neg (local.get $b)) (i32x4.extend_low_i16x8_s (v128.const i16x8 -3 5 -7 9 0 0 0 0)))))
    (local.set $acc (i32x4.extract_lane 0 (local.get $a)))
    (local.set $b (i64x2.add (i64x2.extend_low_i32x4_s (local.get $a)) (i64x2.extmul_high_i32x4_u (i32x4.abs (local.get $a)) (v128.const i32x4 3 5 7 11))))
    (local.set $b (i64x2.sub (i64x2.abs (local.get $b)) (i64x2.neg (i64x2.extend_high_i32x4_u (local.get $a)))))
    (i32.xor (local.get $acc) (i32.wrap_i64 (i64x2.extract_lane 1 (local.get $b))))
  )
)"""),

    ("simd", "f32x4-cmp-rounding-minmax", "SIMD f32x4 sub/div/neg/floor/trunc/nearest/min/max/pmax/cmp, trunc_sat_u, convert_u & demote_f64x2_zero", "simd", False,
     ["f32x4.sub/div/neg/floor/trunc/nearest/min/max/pmax", "f32x4.eq/ne/lt/gt/le/ge", "i32x4.trunc_sat_f32x4_u", "f32x4.demote_f64x2_zero"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $c v128)
    (local.set $a (f32x4.convert_i32x4_u (v128.const i32x4 11 23 37 53)))
    (local.set $b (f32x4.div (local.get $a) (v128.const f32x4 2.0 4.0 3.0 5.0)))
    (local.set $c (f32x4.sub (f32x4.nearest (local.get $b)) (f32x4.floor (f32x4.neg (local.get $b)))))
    (local.set $c (f32x4.pmax (f32x4.min (f32x4.trunc (local.get $c)) (v128.const f32x4 20.0 20.0 20.0 20.0)) (f32x4.demote_f64x2_zero (v128.const f64x2 3.5 7.25))))
    (i32.add
      (i32x4.extract_lane 0 (i32x4.trunc_sat_f32x4_u (f32x4.max (local.get $c) (v128.const f32x4 1.0 1.0 1.0 1.0))))
      (i32x4.bitmask (f32x4.gt (local.get $c) (v128.const f32x4 5.0 5.0 5.0 5.0))))
  )
)"""),

    ("simd", "f64x2-cmp-conv-rounding", "SIMD f64x2 sub/div/abs/neg/ceil/floor/trunc/min/max/pmin/pmax/cmp, convert_low_i32x4 & trunc_sat_u_zero", "simd", False,
     ["f64x2.sub/div/abs/neg/ceil/floor/trunc/min/max/pmin/pmax", "f64x2.lt/le/gt/ge/eq/ne", "f64x2.convert_low_i32x4_s/u", "i32x4.trunc_sat_f64x2_u_zero"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $c v128)
    (local.set $a (f64x2.convert_low_i32x4_s (v128.const i32x4 -15 27 0 0)))
    (local.set $b (f64x2.convert_low_i32x4_u (v128.const i32x4 4 5 0 0)))
    (local.set $c (f64x2.div (f64x2.abs (f64x2.sub (local.get $a) (f64x2.neg (local.get $b)))) (v128.const f64x2 2.0 3.0)))
    (local.set $c (f64x2.pmin (f64x2.max (f64x2.ceil (local.get $c)) (f64x2.floor (local.get $b))) (f64x2.pmax (f64x2.trunc (local.get $c)) (v128.const f64x2 9.0 9.0))))
    (i32.add
      (i32x4.extract_lane 0 (i32x4.trunc_sat_f64x2_u_zero (local.get $c)))
      (i32.mul (i64x2.bitmask (f64x2.le (local.get $c) (v128.const f64x2 10.0 10.0))) (i32.const 100)))
  )
)"""),

    ("tail-call", "return-call-multi-value", "return_call and return_call_indirect with multi-value returns and differing parameter arities", "tail-call,multi-value", False,
     ["return_call multi-value", "return_call_indirect arity change"],
     r"""(module
  (type $t3 (func (param i32 i32 i32) (result i32 i32)))
  (table 1 funcref)
  (elem (i32.const 0) $step3)
  (func $step3 (type $t3) (param $n i32) (param $a i32) (param $b i32) (result i32 i32)
    (if (i32.eqz (local.get $n))
      (then (return (local.get $a) (local.get $b)))
    )
    (return_call $step1 (i32.sub (local.get $n) (i32.const 1)) (i32.add (local.get $a) (local.get $b)))
  )
  (func $step1 (param $n i32) (param $x i32) (result i32 i32)
    (if (i32.eqz (local.get $n))
      (then (return (local.get $x) (i32.const 7)))
    )
    (return_call_indirect (type $t3) (i32.sub (local.get $n) (i32.const 1)) (local.get $x) (i32.const 3) (i32.const 0))
  )
  (func (export "test") (result i32)
    (call $step3 (i32.const 10000) (i32.const 1) (i32.const 2))
    (i32.add)
  )
)"""),

    ("multi-memory", "multi-mem-init-drop", "memory.init and data.drop targeting secondary linear memory $m1", "multi-memory", False,
     ["memory.init $m1 $seg", "data.drop"],
     r"""(module
  (memory $m0 1)
  (memory $m1 1)
  (data $seg "\05\00\00\00\0b\00\00\00")
  (func (export "test") (result i32)
    (memory.init $m1 $seg (i32.const 16) (i32.const 0) (i32.const 8))
    (data.drop $seg)
    (i32.add (i32.load $m1 (i32.const 16)) (i32.load $m1 (i32.const 20)))
  )
)"""),

    ("multi-memory", "multi-mem-bounds-trap", "Secondary memory $m1 enforces its own bounds even after $m0 grows larger", "multi-memory", True,
     ["multi-memory independent bounds trap"],
     r"""(module
  (memory $m0 1 4)
  (memory $m1 1 1)
  (func (export "sanity") (result i32)
    (drop (memory.grow $m0 (i32.const 2)))
    (i32.store $m0 (i32.const 131072) (i32.const 12000))
    (i32.store $m1 (i32.const 0) (i32.const 345))
    (i32.add (i32.load $m0 (i32.const 131072)) (i32.load $m1 (i32.const 0)))
  )
  (func (export "test") (result i32)
    (drop (memory.grow $m0 (i32.const 2)))
    ;; $m0 is 3 pages, $m1 is still 1 page -> offset 65536 MUST trap on $m1
    (i32.load $m1 (i32.const 65536))
  )
)"""),

    ("relaxed-simd", "relaxed-q15mulr", "Relaxed SIMD i16x8.relaxed_q15mulr_s on deterministic non-overflow lanes", "relaxed-simd", False,
     ["i16x8.relaxed_q15mulr_s"],
     r"""(module
  (func (export "test") (result i32)
    (local $v v128)
    (local.set $v (i16x8.relaxed_q15mulr_s (v128.const i16x8 16384 -16384 8192 24576 1000 -2000 3000 4000) (v128.const i16x8 16384 16384 16384 8192 16384 16384 8192 8192)))
    (i32.add (i16x8.extract_lane_s 0 (local.get $v)) (i16x8.extract_lane_s 3 (local.get $v)))
  )
)"""),

    ("typed-function-references", "ref-as-non-null-trap", "ref.as_non_null succeeds on valid typed ref and traps on null", "function-references", True,
     ["ref.as_non_null", "ref.as_non_null null trap"],
     r"""(module
  (type $fn (func (result i32)))
  (elem declare func $ok)
  (func $ok (type $fn) (i32.const 12345))
  (func (export "sanity") (result i32)
    (call_ref $fn (ref.as_non_null (ref.func $ok)))
  )
  (func (export "test") (result i32)
    (drop (ref.as_non_null (ref.null $fn)))
    (i32.const 0)
  )
)"""),

    ("typed-function-references", "call-ref-null-trap", "call_ref traps when invoked on a null typed function reference", "function-references", True,
     ["call_ref null trap"],
     r"""(module
  (type $fn (func (result i32)))
  (elem declare func $ok)
  (func $ok (type $fn) (i32.const 12345))
  (func (export "sanity") (result i32)
    (call_ref $fn (ref.func $ok))
  )
  (func (export "test") (result i32)
    (call_ref $fn (ref.null $fn))
  )
)"""),

    ("typed-function-references", "non-nullable-locals-tables", "Non-nullable typed reference locals and tables initialized with constant ref.func", "function-references", False,
     ["(local (ref $t))", "(table 2 (ref $t) (ref.func $f))"],
     r"""(module
  (type $fn (func (param i32) (result i32)))
  (table $t 2 (ref $fn) (ref.func $inc))
  (elem declare func $dbl)
  (func $inc (type $fn) (param $x i32) (result i32) (i32.add (local.get $x) (i32.const 1)))
  (func $dbl (type $fn) (param $x i32) (result i32) (i32.mul (local.get $x) (i32.const 2)))
  (func (export "test") (result i32)
    (local $f (ref $fn))
    (table.set $t (i32.const 1) (ref.func $dbl))
    (local.set $f (table.get $t (i32.const 1)))
    (call_ref $fn (call_ref $fn (i32.const 10) (table.get $t (i32.const 0))) (local.get $f))
  )
)"""),

    ("gc", "array-copy-fill", "WasmGC array.fill and overlapping forward/backward array.copy", "gc", False,
     ["array.fill", "array.copy"],
     r"""(module
  (type $arr (array (mut i32)))
  (func (export "test") (result i32)
    (local $a (ref $arr))
    (local.set $a (array.new_fixed $arr 6 (i32.const 1) (i32.const 2) (i32.const 3) (i32.const 4) (i32.const 5) (i32.const 6)))
    (array.copy $arr $arr (local.get $a) (i32.const 2) (local.get $a) (i32.const 0) (i32.const 4))
    (array.fill $arr (local.get $a) (i32.const 0) (i32.const 10) (i32.const 2))
    (i32.add (array.get $arr (local.get $a) (i32.const 0)) (i32.add (array.get $arr (local.get $a) (i32.const 2)) (array.get $arr (local.get $a) (i32.const 5))))
  )
)"""),

    ("gc", "array-data-elem-ops", "WasmGC array.new_data, array.init_data, array.new_elem, and array.init_elem", "gc", False,
     ["array.new_data", "array.init_data", "array.new_elem", "array.init_elem"],
     r"""(module
  (type $bytes (array (mut i8)))
  (type $fn (func (result i32)))
  (type $farr (array (mut (ref null $fn))))
  (data $d "\03\07\0b\13")
  (elem $e (ref null $fn) (ref.func $f1) (ref.func $f2))
  (func $f1 (type $fn) (i32.const 20))
  (func $f2 (type $fn) (i32.const 30))
  (func (export "test") (result i32)
    (local $b (ref $bytes))
    (local $f (ref $farr))
    (local.set $b (array.new_data $bytes $d (i32.const 0) (i32.const 4)))
    (array.init_data $bytes $d (local.get $b) (i32.const 0) (i32.const 2) (i32.const 2))
    (local.set $f (array.new_elem $farr $e (i32.const 0) (i32.const 2)))
    (array.init_elem $farr $e (local.get $f) (i32.const 0) (i32.const 1) (i32.const 1))
    (i32.add
      (i32.add (array.get_u $bytes (local.get $b) (i32.const 0)) (array.get_u $bytes (local.get $b) (i32.const 1)))
      (call_ref $fn (array.get $farr (local.get $f) (i32.const 0))))
  )
)"""),

    ("gc", "extern-any-convert", "WasmGC extern.convert_any and any.convert_extern identity round-trip", "gc", False,
     ["extern.convert_any", "any.convert_extern"],
     r"""(module
  (func (export "test") (result i32)
    (local $x externref)
    (local $a anyref)
    (local.set $x (extern.convert_any (ref.i31 (i32.const 88))))
    (local.set $a (any.convert_extern (local.get $x)))
    (i31.get_s (ref.cast (ref i31) (local.get $a)))
  )
)"""),

    ("gc", "br-on-cast-and-rec", "WasmGC isorecursive rec type groups with br_on_cast and br_on_cast_fail", "gc", False,
     ["(rec ...)", "br_on_cast", "br_on_cast_fail"],
     r"""(module
  (rec
    (type $node (sub (struct (field i32) (field (ref null $node)))))
    (type $leaf (sub final $node (struct (field i32) (field (ref null $node)) (field i32))))
  )
  (func (export "test") (result i32)
    (local $r anyref)
    (local $lf (ref $leaf))
    (local.set $r (struct.new $leaf (i32.const 10) (ref.null $node) (i32.const 32)))
    (block $is_leaf (result (ref $leaf))
      (block $not_node (result anyref)
        (drop (br_on_cast $is_leaf anyref (ref $leaf) (local.get $r)))
        (br_on_cast_fail $not_node anyref (ref $node) (local.get $r))
        (return (i32.const 0))
      )
      (return (i32.const -1))
    )
    (local.set $lf)
    (i32.add (struct.get $leaf 0 (local.get $lf)) (struct.get $leaf 2 (local.get $lf)))
  )
)"""),

    ("gc", "array-oob-trap", "WasmGC array.get traps on out-of-bounds index", "gc", True,
     ["array.get OOB trap"],
     r"""(module
  (type $arr (array i32))
  (func (export "sanity") (result i32)
    (array.get $arr (array.new_fixed $arr 2 (i32.const 12345) (i32.const 99)) (i32.const 0))
  )
  (func (export "test") (result i32)
    (array.get $arr (array.new_fixed $arr 2 (i32.const 1) (i32.const 2)) (i32.const 2))
  )
)"""),

    ("memory64", "memory-copy-mixed", "memory.copy between a memory64 and a memory32", "memory64,multi-memory", False,
     ["memory.copy $mem64 $mem32", "memory.copy $mem32 $mem64"],
     r"""(module
  (memory $m64 i64 1)
  (memory $m32 1)
  (func (export "test") (result i32)
    (i32.store $m32 (i32.const 0) (i32.const 777))
    (memory.copy $m64 $m32 (i64.const 16) (i32.const 0) (i32.const 4))
    (memory.copy $m32 $m64 (i32.const 32) (i64.const 16) (i32.const 4))
    (i32.add (i32.load $m64 (i64.const 16)) (i32.load $m32 (i32.const 32)))
  )
)"""),

    ("memory64", "table64-call-indirect-copy", "table64 call_indirect, table.init, and table.copy with i64 indices", "memory64", False,
     ["call_indirect table64", "table.init table64", "table.copy table64"],
     r"""(module
  (type $fn (func (result i32)))
  (table $t64 i64 6 funcref)
  (elem $e func $f1 $f2)
  (func $f1 (type $fn) (i32.const 23))
  (func $f2 (type $fn) (i32.const 41))
  (func (export "test") (result i32)
    (table.init $t64 $e (i64.const 0) (i32.const 0) (i32.const 2))
    (table.copy $t64 $t64 (i64.const 3) (i64.const 0) (i64.const 2))
    (i32.add (call_indirect $t64 (type $fn) (i64.const 3)) (call_indirect $t64 (type $fn) (i64.const 4)))
  )
)"""),

    ("exceptions", "catch-all-ref-multi-val", "try_table catch_all_ref + multi-value exception payload + cross-function stack unwinding", "exceptions", False,
     ["catch_all_ref", "multi-value tag", "cross-function unwind", "throw_ref"],
     r"""(module
  (tag $pair (param i32 i64))
  (func $boom
    (throw $pair (i32.const 19) (i64.const 23))
  )
  (func (export "test") (result i32)
    (local $exn exnref)
    (block $outer (result i32 i64)
      (block $caught (result exnref)
        (try_table (catch_all_ref $caught)
          (call $boom)
        )
        (return (i32.const 0))
      )
      (local.set $exn)
      (try_table (catch $pair $outer)
        (throw_ref (local.get $exn))
      )
      (return (i32.const -1))
    )
    (i32.wrap_i64)
    (i32.add)
  )
)"""),

    ("exceptions", "throw-ref-null-trap", "throw_ref traps when given a null exnref", "exceptions", True,
     ["throw_ref null trap"],
     r"""(module
  (tag $e (param i32))
  (func (export "sanity") (result i32)
    (block $h (result i32)
      (try_table (catch $e $h)
        (throw $e (i32.const 12345))
      )
      (i32.const 0)
    )
  )
  (func (export "test") (result i32)
    (throw_ref (ref.null exn))
  )
)"""),

    ("threads", "atomic-subword-rmw", "Sub-word i32/i64 atomic loads, stores, RMW (8/16/32-bit), and sub-word cmpxchg", "threads", False,
     ["i32.atomic.load8_u/16_u", "i32.atomic.rmw8/16.*_u", "i64.atomic.rmw8/16/32.*_u"],
     r"""(module
  (memory 1 2 shared)
  (func (export "test") (result i32)
    (local $acc i32)
    (i32.atomic.store16 (i32.const 0) (i32.const 0x0102))
    (local.set $acc (i32.atomic.rmw16.add_u (i32.const 0) (i32.const 0x0010)))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw16.cmpxchg_u (i32.const 0) (i32.const 0x0112) (i32.const 0x0220))))
    (i32.atomic.store8 (i32.const 8) (i32.const 0x55))
    (drop (i32.atomic.rmw8.xor_u (i32.const 8) (i32.const 0x0f)))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.load8_u (i32.const 8))))
    (i64.atomic.store32 (i32.const 16) (i64.const 100))
    (drop (i64.atomic.rmw32.xchg_u (i32.const 16) (i64.const 250)))
    (i32.add (local.get $acc) (i32.wrap_i64 (i64.atomic.load32_u (i32.const 16))))
  )
)"""),

    ("threads", "atomic-unaligned-trap", "Unaligned atomic access traps per Threads specification", "threads", True,
     ["i32.atomic.load unaligned trap"],
     r"""(module
  (memory 1 2 shared)
  (func (export "sanity") (result i32)
    (i32.atomic.store (i32.const 0) (i32.const 12345))
    (i32.atomic.load (i32.const 0))
  )
  (func (export "test") (result i32)
    (i32.atomic.load (i32.const 1))
  )
)"""),

    ("custom-page-sizes", "page-size-1-max-limit", "Custom page size (pagesize 1) memory.grow exceeding max returns -1 without growing", "custom-page-sizes", False,
     ["(memory (pagesize 1)) max grow -1"],
     r"""(module
  (memory 64 80 (pagesize 1))
  (func (export "test") (result i32)
    (local $r1 i32) (local $r2 i32)
    (local.set $r1 (memory.grow (i32.const 16)))
    (local.set $r2 (memory.grow (i32.const 1)))
    (i32.add (i32.mul (local.get $r1) (i32.const 1000)) (i32.add (i32.mul (memory.size) (i32.const 10)) (i32.eq (local.get $r2) (i32.const -1))))
  )
)"""),

    ("legacy-exceptions", "try-delegate", "Legacy Phase-3 exception handling: try ... delegate forwarding past inner catch", "legacy-exceptions", False,
     ["try", "delegate"],
     r"""(module
  (tag $e (param i32))
  (func (export "test") (result i32)
    try (result i32)
      try (result i32)
        try (result i32)
          i32.const 42
          throw $e
        delegate 1
      catch $e
        drop
        i32.const 999
      end
    catch $e
    end
  )
)"""),

    ("stack-switching", "cont-bind-multi-suspend", "Stack switching: cont.bind argument application and suspend returning values from resume", "stack-switching,function-references", False,
     ["cont.bind", "suspend result", "resume value passing"],
     r"""(module
  (type $fn2 (func (param i32 i32) (result i32)))
  (type $fn1 (func (param i32) (result i32)))
  (type $ct2 (cont $fn2))
  (type $ct1 (cont $fn1))
  (tag $ask (param i32) (result i32))
  (elem declare func $worker)
  (func $worker (type $fn2) (param $a i32) (param $b i32) (result i32)
    (i32.add (i32.add (local.get $a) (local.get $b)) (suspend $ask (i32.const 7)))
  )
  (func (export "test") (result i32)
    (local $k (ref $ct1))
    (local $c (ref $ct1))
    (local $q i32)
    (local.set $c (cont.bind $ct2 $ct1 (i32.const 10) (cont.new $ct2 (ref.func $worker))))
    (block $on_ask (result i32 (ref $ct1))
      (return (resume $ct1 (on $ask $on_ask) (i32.const 20) (local.get $c)))
    )
    (local.set $k)
    (local.set $q)
    (resume $ct1 (i32.mul (local.get $q) (i32.const 3)) (local.get $k))
  )
)"""),

    ("stack-switching", "cont-double-resume-trap", "Stack switching: resuming an already-consumed one-shot continuation traps", "stack-switching,function-references", True,
     ["one-shot continuation double-resume trap"],
     r"""(module
  (type $fn (func (result i32)))
  (type $ct (cont $fn))
  (elem declare func $ok)
  (func $ok (type $fn) (i32.const 12345))
  (func (export "sanity") (result i32)
    (resume $ct (cont.new $ct (ref.func $ok)))
  )
  (func (export "test") (result i32)
    (local $c (ref $ct))
    (local.set $c (cont.new $ct (ref.func $ok)))
    (drop (resume $ct (local.get $c)))
    (resume $ct (local.get $c))
  )
)"""),
]

def run_oracle_node(wasm_path, fid, export_name="test"):
    js = r"""
const fs = require('fs');
const bytes = fs.readFileSync(process.argv[1]);
const exp = process.argv[2] || 'test';
try {
  const mod = new WebAssembly.Module(bytes);
  const inst = new WebAssembly.Instance(mod, {});
  const res = inst.exports[exp]();
  console.log(JSON.stringify({ ok: true, val: String(res >>> 0) }));
} catch (e) {
  console.log(JSON.stringify({ ok: false, err: String(e) }));
}
"""
    extra = ["--experimental-wasm-wasmfx"] if fid == "stack-switching" else []
    p = subprocess.run(["node", *extra, "-e", js, wasm_path, export_name], capture_output=True, text=True)
    if p.returncode == 0 and p.stdout.strip():
        return json.loads(p.stdout.strip().splitlines()[-1])
    return {"ok": False, "err": p.stderr.strip()}

def run_oracle_wasmtime(wasm_path, feat_flags, export_name="test"):
    cmd = ["wasmtime", "run", "--invoke", export_name]
    for fl in feat_flags:
        cmd += ["-W", fl]
    cmd.append(wasm_path)
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode == 0:
        out = p.stdout.strip().splitlines()[-1].strip()
        val = int(out) & 0xffffffff
        return {"ok": True, "val": str(val)}
    return {"ok": False, "err": p.stderr.strip()}

NEG_GATE = {
    "mutable-globals": ["-mutable-global"],
    "sign-extension": ["-sign-extension"],
    "saturating-float-to-int": ["-saturating-float-to-int"],
    "multi-value": ["-multi-value"],
    "bulk-memory": ["-bulk-memory", "-reference-types", "-function-references", "-gc"],
    "reference-types": ["-reference-types", "-function-references", "-gc", "-exceptions", "-legacy-exceptions"],
    "simd": ["-simd", "-relaxed-simd"],
    "tail-call": ["-tail-call"],
    "extended-const": ["-extended-const"],
    "multi-memory": ["-multi-memory"],
    "relaxed-simd": ["-relaxed-simd"],
    "typed-function-references": ["-function-references", "-gc"],
    "gc": ["-gc"],
    "memory64": ["-memory64"],
    "exceptions": ["-exceptions"],
    "threads": ["-threads"],
    "wide-arithmetic": ["-wide-arithmetic"],
    "custom-page-sizes": ["-custom-page-sizes"],
    "legacy-exceptions": ["-legacy-exceptions"],
    "stack-switching": ["-stack-switching"],
}

WT_FLAGS = {
    "wide-arithmetic": ["wide-arithmetic=y"],
    "custom-page-sizes": ["custom-page-sizes=y"],
    "legacy-exceptions": ["exceptions=y"],
    "stack-switching": ["stack-switching=y", "function-references=y", "exceptions=y"],
    "threads": ["threads=y"],
    "memory64": ["memory64=y", "multi-memory=y"],
    "gc": ["gc=y", "function-references=y"],
    "typed-function-references": ["function-references=y", "tail-call=y"],
    "exceptions": ["exceptions=y"],
    "relaxed-simd": ["relaxed-simd=y"],
    "multi-memory": ["multi-memory=y"],
    "tail-call": ["tail-call=y"],
    "extended-const": ["extended-const=y"],
}

# Remove stale generated subdirectories before rebuilding cleanly.
for name in os.listdir(ROOT):
    full = os.path.join(ROOT, name)
    if os.path.isdir(full) and not name.startswith("."):
        shutil.rmtree(full)

entries = []
for fid, cid, title, vfeats, expect_trap, spec_ops, wat in TESTS:
    cdir = os.path.join(ROOT, fid, cid)
    os.makedirs(cdir, exist_ok=True)
    wat_path = os.path.join(cdir, "test.wat")
    wasm_path = os.path.join(cdir, "out.wasm")
    with open(wat_path, "w") as f:
        f.write(wat.strip() + "\n")
    subprocess.check_call(["wasm-tools", "parse", wat_path, "-o", wasm_path])
    subprocess.check_call(["wasm-tools", "validate", f"--features={vfeats}", wasm_path])
    assert fid in NEG_GATE, f"Missing NEG_GATE for feature {fid}"
    neg_cmd = ["wasm-tools", "validate", "--features=all," + ",".join(NEG_GATE[fid]), wasm_path]
    neg = subprocess.run(neg_cmd, capture_output=True, text=True)
    assert neg.returncode != 0, f"NEGATIVE GATE FAILED: {fid}/{cid} still validates with {NEG_GATE[fid]}!"
    raw = open(wasm_path, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()

    expected = None
    oracle_src = None
    if not expect_trap:
        nr = run_oracle_node(wasm_path, fid)
        wr = run_oracle_wasmtime(wasm_path, WT_FLAGS.get(fid, []))
        if nr["ok"] and wr["ok"]:
            assert nr["val"] == wr["val"], f"Oracle mismatch on {fid}/{cid}: node={nr['val']} wasmtime={wr['val']}"
            expected = nr["val"]
            oracle_src = "v8+wasmtime"
        elif nr["ok"]:
            expected = nr["val"]
            oracle_src = "v8"
        elif wr["ok"]:
            expected = wr["val"]
            oracle_src = "wasmtime"
        else:
            raise RuntimeError(f"Neither node nor wasmtime ran {fid}/{cid}: node={nr['err'][:80]} wt={wr['err'][:80]}")
        assert expected is not None and str(expected).strip() != ""
    else:
        ns = run_oracle_node(wasm_path, fid, "sanity")
        nt = run_oracle_node(wasm_path, fid, "test")
        ws = run_oracle_wasmtime(wasm_path, WT_FLAGS.get(fid, []), "sanity")
        wt = run_oracle_wasmtime(wasm_path, WT_FLAGS.get(fid, []), "test")
        v8_ok = ns["ok"] and ns["val"] == "12345" and (not nt["ok"])
        wt_ok = ws["ok"] and ws["val"] == "12345" and (not wt["ok"])
        assert v8_ok or wt_ok, f"Trap oracle failed on {fid}/{cid}: v8=({ns},{nt}) wt=({ws},{wt})"
        oracle_src = "v8+wasmtime-trap" if (v8_ok and wt_ok) else ("v8-trap" if v8_ok else "wasmtime-trap")

    entry = {
        "id": f"features/{fid}/{cid}",
        "feature": fid,
        "case": cid,
        "title": title,
        "wasm": f"features/{fid}/{cid}/out.wasm",
        "wat": f"features/{fid}/{cid}/test.wat",
        "export": "test",
        "args": [],
        "expected": [expected] if expected is not None else [],
        "expect_trap": expect_trap,
        "validate_features": vfeats,
        "spec_ops": spec_ops,
        "bytes": len(raw),
        "sha256": sha,
        "oracle": oracle_src,
    }
    if expect_trap:
        entry["sanity_export"] = "sanity"
        entry["sanity_expected"] = ["12345"]
    entries.append(entry)
    print(f"  ✓ features/{fid}/{cid:24s} ({len(raw):4d} B) expected={'TRAP' if expect_trap else expected} [{oracle_src}]")

out_manifest = {
    "schema": 2,
    "generated_at": "2026-12-15",
    "count": len(entries),
    "tests": entries,
}
with open(os.path.join(ROOT, "manifest.json"), "w") as f:
    json.dump(out_manifest, f, indent=2)
    f.write("\n")
print(f"\nBuilt & verified {len(entries)} atomic spec feature tests across {len(set(e['feature'] for e in entries))} proposals -> corpora/features/manifest.json")
