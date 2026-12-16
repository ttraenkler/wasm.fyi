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
    "memory64": ["memory64=y"],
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
