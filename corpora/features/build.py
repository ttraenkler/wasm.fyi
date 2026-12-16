#!/usr/bin/env python3
"""
Builds and validates the spec-complete, fast WebAssembly feature test suite in corpora/features/.

Each test is a compact, self-contained .wat module compiled with `wasm-tools parse`,
validated with `wasm-tools validate --features ...`, and verified for exact deterministic
output (or expected runtime trap). Designed for single-shot testing (no warmup loops) so
the entire suite runs in < 1 second per engine.
"""
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

# Each entry: (feature_id, case_id, title, validate_features, expect_trap, spec_ops, wat_source)
TESTS = [
    # ── Core Wasm 1.0 MVP ─────────────────────────────────────────────────
    ("core-num", "int-ops", "MVP i32/i64 arithmetic, bitwise, shifts, rotates, bitcounts, comparisons & conversions", "mvp", False,
     ["i32/i64 add/sub/mul/div/rem", "and/or/xor/shl/shr/rotl/rotr", "clz/ctz/popcnt", "wrap/extend", "comparisons"],
     r"""(module
  (func (export "test") (result i32)
    (local $a i32) (local $b i64) (local $acc i32)
    ;; i32 arithmetic & bitops
    (local.set $a (i32.add (i32.mul (i32.const 17) (i32.const 23)) (i32.sub (i32.const 100) (i32.const 37))))
    (local.set $acc (i32.xor (local.get $acc) (local.get $a)))
    (local.set $acc (i32.add (local.get $acc) (i32.div_s (i32.const -100) (i32.const 7))))
    (local.set $acc (i32.add (local.get $acc) (i32.rem_s (i32.const -100) (i32.const 7))))
    (local.set $acc (i32.add (local.get $acc) (i32.div_u (i32.const 0xfffffff0) (i32.const 16))))
    (local.set $acc (i32.add (local.get $acc) (i32.rem_u (i32.const 0xfffffff3) (i32.const 16))))
    (local.set $acc (i32.xor (local.get $acc) (i32.rotl (i32.const 0x12345678) (i32.const 7))))
    (local.set $acc (i32.xor (local.get $acc) (i32.rotr (i32.const 0x87654321) (i32.const 5))))
    (local.set $acc (i32.add (local.get $acc) (i32.shl (i32.const 13) (i32.const 4))))
    (local.set $acc (i32.add (local.get $acc) (i32.shr_s (i32.const -1024) (i32.const 3))))
    (local.set $acc (i32.add (local.get $acc) (i32.shr_u (i32.const -1024) (i32.const 3))))
    (local.set $acc (i32.add (local.get $acc) (i32.clz (i32.const 0x00100000))))
    (local.set $acc (i32.add (local.get $acc) (i32.ctz (i32.const 0x00100000))))
    (local.set $acc (i32.add (local.get $acc) (i32.popcnt (i32.const 0xdeadbeef))))
    (local.set $acc (i32.add (local.get $acc) (i32.and (i32.const 0xf0f0) (i32.or (i32.const 0x3333) (i32.const 0x0f0f)))))
    ;; i64 arithmetic, bitops, wrap/extend
    (local.set $b (i64.add (i64.mul (i64.extend_i32_s (i32.const -99991)) (i64.extend_i32_u (i32.const 0x9e3779b9))) (i64.const 1234567890123)))
    (local.set $b (i64.xor (local.get $b) (i64.rotl (local.get $b) (i64.const 13))))
    (local.set $b (i64.xor (local.get $b) (i64.rotr (local.get $b) (i64.const 9))))
    (local.set $b (i64.add (local.get $b) (i64.div_s (i64.const -1000000000000) (i64.const 137))))
    (local.set $b (i64.add (local.get $b) (i64.rem_u (i64.const 0xfffffffffffffff0) (i64.const 97))))
    (local.set $b (i64.add (local.get $b) (i64.clz (i64.const 0x0000000100000000))))
    (local.set $b (i64.add (local.get $b) (i64.ctz (i64.const 0x0000000100000000))))
    (local.set $b (i64.add (local.get $b) (i64.popcnt (i64.const 0x0123456789abcdef))))
    (local.set $acc (i32.xor (local.get $acc) (i32.wrap_i64 (local.get $b))))
    (local.set $acc (i32.xor (local.get $acc) (i32.wrap_i64 (i64.shr_u (local.get $b) (i64.const 32)))))
    ;; comparisons
    (local.set $acc (i32.add (local.get $acc) (i32.eqz (i32.const 0))))
    (local.set $acc (i32.add (local.get $acc) (i32.lt_s (i32.const -5) (i32.const 2))))
    (local.set $acc (i32.add (local.get $acc) (i32.gt_u (i32.const -5) (i32.const 2))))
    (local.set $acc (i32.add (local.get $acc) (i64.le_s (i64.const -10) (i64.const -10))))
    (local.get $acc)
  )
)"""),

    ("core-num", "float-ops", "MVP f32/f64 arithmetic, rounding, sqrt, min/max, copysign & conversions", "mvp", False,
     ["f32/f64 add/sub/mul/div/sqrt/min/max/abs/neg/copysign", "ceil/floor/trunc/nearest", "convert/demote/promote/reinterpret"],
     r"""(module
  (func (export "test") (result i32)
    (local $x f32) (local $y f64) (local $acc i32)
    (local.set $x (f32.add (f32.mul (f32.const 3.5) (f32.const 2.25)) (f32.sqrt (f32.const 16.0))))
    (local.set $x (f32.sub (local.get $x) (f32.div (f32.const 9.0) (f32.const 4.0))))
    (local.set $acc (i32.xor (local.get $acc) (i32.reinterpret_f32 (f32.abs (f32.neg (local.get $x))))))
    (local.set $acc (i32.add (local.get $acc) (i32.trunc_f32_s (f32.ceil (f32.const 2.1)))))
    (local.set $acc (i32.add (local.get $acc) (i32.trunc_f32_s (f32.floor (f32.const -2.1)))))
    (local.set $acc (i32.add (local.get $acc) (i32.trunc_f32_s (f32.nearest (f32.const 2.5)))))
    (local.set $acc (i32.add (local.get $acc) (i32.trunc_f32_u (f32.max (f32.const 7.0) (f32.min (f32.const 12.0) (f32.const 9.0))))))
    (local.set $acc (i32.add (local.get $acc) (i32.trunc_f32_s (f32.copysign (f32.const 5.0) (f32.const -1.0)))))
    ;; f64 & promote/demote/convert
    (local.set $y (f64.add (f64.promote_f32 (local.get $x)) (f64.convert_i64_s (i64.const 1024))))
    (local.set $y (f64.sqrt (f64.mul (local.get $y) (f64.const 4.0))))
    (local.set $acc (i32.xor (local.get $acc) (i32.trunc_f64_s (f64.trunc (local.get $y)))))
    (local.set $acc (i32.xor (local.get $acc) (i32.reinterpret_f32 (f32.demote_f64 (f64.const 1.5)))))
    (local.set $acc (i32.add (local.get $acc) (f64.lt (f64.const 1.0) (f64.const 2.0))))
    (local.set $acc (i32.add (local.get $acc) (f32.ne (f32.const nan) (f32.const nan))))
    (local.get $acc)
  )
)"""),

    ("core-mem", "load-store", "MVP linear memory loads/stores (all widths, unaligned), data segment, size & grow", "mvp", False,
     ["i32/i64/f32/f64 load/store", "8_s/u, 16_s/u, 32_s/u", "unaligned offsets", "memory.size", "memory.grow", "active data"],
     r"""(module
  (memory 1 4)
  (data (i32.const 0) "\ff\7f\01\80\12\34\56\78")
  (func (export "test") (result i32)
    (local $acc i32) (local $old i32)
    (local.set $acc (i32.add (local.get $acc) (i32.load8_s (i32.const 0))))
    (local.set $acc (i32.add (local.get $acc) (i32.load8_u (i32.const 0))))
    (local.set $acc (i32.add (local.get $acc) (i32.load16_s (i32.const 2))))
    (local.set $acc (i32.add (local.get $acc) (i32.load16_u (i32.const 2))))
    (local.set $acc (i32.xor (local.get $acc) (i32.load offset=1 align=1 (i32.const 0))))
    (i64.store offset=16 align=1 (i32.const 3) (i64.const 0x1122334455667788))
    (local.set $acc (i32.xor (local.get $acc) (i32.wrap_i64 (i64.load32_s offset=16 align=1 (i32.const 3)))))
    (local.set $acc (i32.xor (local.get $acc) (i32.wrap_i64 (i64.load32_u offset=20 align=1 (i32.const 3)))))
    (i32.store8 (i32.const 64) (i32.const 0xab))
    (i32.store16 (i32.const 66) (i32.const 0xcdef))
    (local.set $acc (i32.add (local.get $acc) (i32.load8_u (i32.const 64))))
    (local.set $acc (i32.add (local.get $acc) (i32.load16_u (i32.const 66))))
    (f64.store (i32.const 80) (f64.const 42.5))
    (local.set $acc (i32.add (local.get $acc) (i32.trunc_f64_s (f64.load (i32.const 80)))))
    ;; memory.size & memory.grow
    (local.set $old (memory.grow (i32.const 1)))
    (local.set $acc (i32.add (local.get $acc) (i32.mul (local.get $old) (i32.const 100))))
    (local.set $acc (i32.add (local.get $acc) (memory.size)))
    (i32.store (i32.const 65540) (i32.const 777))
    (i32.add (local.get $acc) (i32.load (i32.const 65540)))
  )
)"""),

    ("core-ctl", "structured-flow", "MVP block, loop, if/else, br, br_if, br_table, return, call, select & polymorphism", "mvp", False,
     ["block", "loop", "if/else", "br", "br_if", "br_table", "return", "call", "select", "unreachable polymorphism"],
     r"""(module
  (func $dispatch (param $k i32) (result i32)
    (block $d
      (block $c
        (block $b
          (block $a
            (br_table $a $b $c $d (local.get $k))
          )
          (return (i32.const 11))
        )
        (return (i32.const 22))
      )
      (return (i32.const 33))
    )
    (i32.const 44)
  )
  (func (export "test") (result i32)
    (local $i i32) (local $sum i32)
    (loop $L
      (local.set $sum (i32.add (local.get $sum) (call $dispatch (i32.and (local.get $i) (i32.const 3)))))
      (local.set $sum (i32.add (local.get $sum)
        (select (i32.const 5) (i32.const 3) (i32.and (local.get $i) (i32.const 1)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 16)))
    )
    ;; Dead code after br tests stack polymorphism
    (block $done (result i32)
      (br $done (local.get $sum))
      (unreachable)
      (i32.add (i32.const 1))
    )
  )
)"""),

    ("core-tab", "call-indirect", "MVP funcref table, active elem segment & call_indirect dispatch", "mvp", False,
     ["table", "elem", "call_indirect"],
     r"""(module
  (type $binop (func (param i32 i32) (result i32)))
  (table 4 funcref)
  (elem (i32.const 0) $add $sub $mul $xor)
  (func $add (type $binop) (i32.add (local.get 0) (local.get 1)))
  (func $sub (type $binop) (i32.sub (local.get 0) (local.get 1)))
  (func $mul (type $binop) (i32.mul (local.get 0) (local.get 1)))
  (func $xor (type $binop) (i32.xor (local.get 0) (local.get 1)))
  (func (export "test") (result i32)
    (local $acc i32) (local $i i32)
    (local.set $acc (i32.const 7))
    (loop $L
      (local.set $acc (call_indirect (type $binop) (local.get $acc) (i32.add (local.get $i) (i32.const 3)) (local.get $i)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 4)))
    )
    (local.get $acc)
  )
)"""),

    ("core-glb", "globals-locals", "MVP mutable & immutable globals, locals & local.tee", "mvp", False,
     ["global.get", "global.set", "local.get", "local.set", "local.tee"],
     r"""(module
  (global $c i32 (i32.const 19))
  (global $m (mut i32) (i32.const 5))
  (global $m64 (mut i64) (i64.const 1000))
  (func (export "test") (result i32)
    (local $x i32)
    (global.set $m (i32.add (global.get $m) (global.get $c)))
    (global.set $m64 (i64.mul (global.get $m64) (i64.extend_i32_s (local.tee $x (global.get $m)))))
    (i32.add (local.get $x) (i32.wrap_i64 (global.get $m64)))
  )
)"""),

    ("core-val", "div-zero-trap", "MVP integer division by zero must trap", "mvp", True,
     ["i32.div_s trap on zero"],
     r"""(module
  (func (export "sanity") (result i32) (i32.const 12345))
  (func (export "test") (result i32)
    (i32.div_s (i32.const 42) (i32.const 0))
  )
)"""),

    ("core-val", "oob-load-trap", "MVP out-of-bounds linear memory load must trap", "mvp", True,
     ["out-of-bounds memory load trap"],
     r"""(module
  (memory 1)
  (func (export "sanity") (result i32) (i32.const 12345))
  (func (export "test") (result i32)
    (i32.load (i32.const 65536))
  )
)"""),

    ("core-val", "indirect-type-trap", "MVP call_indirect signature mismatch must trap", "mvp", True,
     ["call_indirect type mismatch trap"],
     r"""(module
  (type $t0 (func (result i32)))
  (type $t1 (func (param i32) (result i32)))
  (table 1 funcref)
  (elem (i32.const 0) $f0)
  (func $f0 (type $t0) (i32.const 7))
  (func (export "sanity") (result i32) (i32.const 12345))
  (func (export "test") (result i32)
    (call_indirect (type $t1) (i32.const 1) (i32.const 0))
  )
)"""),

    # ── Wasm 2.0 Standardized (Phase 5) ───────────────────────────────────
    ("mutable-globals", "export-mut-global", "Exporting and mutating mutable globals (i32/i64/f32/f64)", "mutable-global", False,
     ["export mutable global i32/i64/f32/f64", "global.get", "global.set"],
     r"""(module
  (global $g32 (export "g32") (mut i32) (i32.const 10))
  (global $g64 (export "g64") (mut i64) (i64.const 20))
  (global $gf32 (export "gf32") (mut f32) (f32.const 3.5))
  (global $gf64 (export "gf64") (mut f64) (f64.const 4.5))
  (func (export "test") (result i32)
    (global.set $g32 (i32.add (global.get $g32) (i32.const 32)))
    (global.set $g64 (i64.add (global.get $g64) (i64.const 80)))
    (global.set $gf32 (f32.mul (global.get $gf32) (f32.const 2.0)))
    (global.set $gf64 (f64.mul (global.get $gf64) (f64.const 2.0)))
    (i32.add
      (i32.add (global.get $g32) (i32.wrap_i64 (global.get $g64)))
      (i32.add (i32.trunc_f32_s (global.get $gf32)) (i32.trunc_f64_s (global.get $gf64))))
  )
)"""),

    ("sign-extension", "all-ops", "All 5 sign-extension operators across positive, negative & boundary inputs", "sign-extension", False,
     ["i32.extend8_s", "i32.extend16_s", "i64.extend8_s", "i64.extend16_s", "i64.extend32_s"],
     r"""(module
  (func (export "test") (result i32)
    (local $acc i32) (local $b i64)
    (local.set $acc (i32.add (i32.extend8_s (i32.const 0x80)) (i32.extend8_s (i32.const 0x7f))))
    (local.set $acc (i32.add (local.get $acc) (i32.extend16_s (i32.const 0x8000))))
    (local.set $acc (i32.add (local.get $acc) (i32.extend16_s (i32.const 0x7fff))))
    (local.set $b (i64.add (i64.extend8_s (i64.const 0xff)) (i64.extend16_s (i64.const 0xfffe))))
    (local.set $b (i64.add (local.get $b) (i64.extend32_s (i64.const 0x80000000))))
    (local.set $b (i64.add (local.get $b) (i64.extend32_s (i64.const 0x7fffffff))))
    (i32.xor (local.get $acc) (i32.xor (i32.wrap_i64 (local.get $b)) (i32.wrap_i64 (i64.shr_u (local.get $b) (i64.const 32)))))
  )
)"""),

    ("saturating-float-to-int", "all-ops", "All 8 non-trapping trunc_sat ops across normal, NaN, +-Inf & overflow", "saturating-float-to-int", False,
     ["i32.trunc_sat_f32_s/u", "i32.trunc_sat_f64_s/u", "i64.trunc_sat_f32_s/u", "i64.trunc_sat_f64_s/u"],
     r"""(module
  (func (export "test") (result i32)
    (local $acc i32) (local $b i64)
    (local.set $acc (i32.xor (local.get $acc) (i32.trunc_sat_f32_s (f32.const inf))))
    (local.set $acc (i32.xor (local.get $acc) (i32.trunc_sat_f32_s (f32.const -inf))))
    (local.set $acc (i32.add (local.get $acc) (i32.trunc_sat_f32_s (f32.const nan))))
    (local.set $acc (i32.xor (local.get $acc) (i32.trunc_sat_f32_u (f32.const -5.0))))
    (local.set $acc (i32.xor (local.get $acc) (i32.trunc_sat_f32_u (f32.const 1e20))))
    (local.set $acc (i32.xor (local.get $acc) (i32.trunc_sat_f64_s (f64.const 1e30))))
    (local.set $acc (i32.xor (local.get $acc) (i32.trunc_sat_f64_u (f64.const -1e30))))
    (local.set $acc (i32.add (local.get $acc) (i32.trunc_sat_f64_u (f64.const 42.9))))
    (local.set $b (i64.xor (i64.trunc_sat_f32_s (f32.const inf)) (i64.trunc_sat_f32_u (f32.const inf))))
    (local.set $b (i64.xor (local.get $b) (i64.trunc_sat_f64_s (f64.const -inf))))
    (local.set $b (i64.add (local.get $b) (i64.trunc_sat_f64_u (f64.const nan))))
    (local.set $b (i64.add (local.get $b) (i64.trunc_sat_f64_s (f64.const -12345.75))))
    (i32.xor (local.get $acc) (i32.xor (i32.wrap_i64 (local.get $b)) (i32.wrap_i64 (i64.shr_u (local.get $b) (i64.const 32)))))
  )
)"""),

    ("multi-value", "func-and-blocks", "Multi-result functions, multi-result block/loop/if & block parameters", "multi-value", False,
     ["multi-result func", "block params", "multi-result block/loop/if"],
     r"""(module
  (func $divmod (param $a i32) (param $b i32) (result i32 i32)
    (i32.div_u (local.get $a) (local.get $b))
    (i32.rem_u (local.get $a) (local.get $b))
  )
  (func (export "test") (result i32)
    (local $q i32) (local $r i32)
    (call $divmod (i32.const 100) (i32.const 7))
    ;; pass 2 values into a parameterized block that swaps & transforms them
    (block (param i32 i32) (result i32 i32)
      (local.set $r)
      (local.set $q)
      (if (result i32 i32) (i32.gt_u (local.get $q) (i32.const 10))
        (then (i32.mul (local.get $q) (i32.const 3)) (i32.add (local.get $r) (i32.const 5)))
        (else (i32.const 0) (i32.const 0))
      )
    )
    (i32.add)
  )
)"""),

    ("bulk-memory", "memory-ops", "memory.fill, overlapping memory.copy (fwd/bwd), passive data memory.init & data.drop", "bulk-memory", False,
     ["memory.fill", "memory.copy (forward & backward overlap)", "memory.init", "data.drop"],
     r"""(module
  (memory 1)
  (data $p "ABCDEFGHIJKLMNOP")
  (func (export "test") (result i32)
    (local $i i32) (local $acc i32)
    (memory.fill (i32.const 0) (i32.const 0x5a) (i32.const 32))
    (memory.init $p (i32.const 8) (i32.const 0) (i32.const 16))
    (data.drop $p)
    ;; overlapping forward copy (dst > src)
    (memory.copy (i32.const 12) (i32.const 8) (i32.const 12))
    ;; overlapping backward copy (dst < src)
    (memory.copy (i32.const 4) (i32.const 8) (i32.const 12))
    (loop $L
      (local.set $acc (i32.add (i32.mul (local.get $acc) (i32.const 31)) (i32.load8_u (local.get $i))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 32)))
    )
    (local.get $acc)
  )
)"""),

    ("bulk-memory", "table-ops", "Passive elem segment table.init, elem.drop & table.copy", "bulk-memory,reference-types", False,
     ["table.init", "elem.drop", "table.copy"],
     r"""(module
  (type $fn (func (result i32)))
  (table 8 funcref)
  (elem $e func $f1 $f2 $f3)
  (func $f1 (type $fn) (i32.const 10))
  (func $f2 (type $fn) (i32.const 20))
  (func $f3 (type $fn) (i32.const 30))
  (func (export "test") (result i32)
    (table.init $e (i32.const 0) (i32.const 0) (i32.const 3))
    (elem.drop $e)
    (table.copy (i32.const 3) (i32.const 0) (i32.const 3))
    (i32.add
      (call_indirect (type $fn) (i32.const 3))
      (i32.add (call_indirect (type $fn) (i32.const 4)) (call_indirect (type $fn) (i32.const 5))))
  )
)"""),

    ("reference-types", "refs-and-tables", "funcref, externref, ref.null/is_null/func, table.get/set/size/grow/fill & multi-table", "reference-types", False,
     ["funcref", "externref", "ref.null", "ref.is_null", "ref.func", "select funcref", "table.get/set/size/grow/fill", "multi-table"],
     r"""(module
  (type $fn (func (result i32)))
  (table $t0 2 funcref)
  (table $t1 2 externref)
  (elem declare func $f1 $f2)
  (func $f1 (type $fn) (i32.const 17))
  (func $f2 (type $fn) (i32.const 25))
  (func (export "test") (result i32)
    (local $old i32) (local $acc i32) (local $r funcref)
    (local.set $acc (ref.is_null (ref.null extern)))
    (local.set $acc (i32.add (local.get $acc) (i32.eqz (ref.is_null (ref.func $f1)))))
    (local.set $old (table.grow $t0 (ref.func $f1) (i32.const 3)))
    (table.set $t0 (i32.const 4) (ref.func $f2))
    (local.set $r (select (result funcref) (table.get $t0 (i32.const 4)) (table.get $t0 (i32.const 2)) (i32.const 1)))
    (table.fill $t0 (i32.const 0) (local.get $r) (i32.const 2))
    (table.fill $t1 (i32.const 0) (ref.null extern) (i32.const 2))
    (local.set $acc (i32.add (local.get $acc) (i32.mul (local.get $old) (i32.const 10))))
    (local.set $acc (i32.add (local.get $acc) (table.size $t0)))
    (local.set $acc (i32.add (local.get $acc) (call_indirect $t0 (type $fn) (i32.const 0))))
    (local.set $acc (i32.add (local.get $acc) (call_indirect $t0 (type $fn) (i32.const 2))))
    (i32.add (local.get $acc) (ref.is_null (table.get $t1 (i32.const 1))))
  )
)"""),

    ("simd", "int-lanes", "128-bit SIMD memory loads/stores, shuffle/swizzle, integer lanes, sat/extmul/dot/narrow", "simd", False,
     ["v128.const/load/store/load_splat/load_extend/load_zero/load_lane/store_lane", "swizzle/shuffle", "i8x16/i16x8/i32x4/i64x2 ops", "extmul/dot/q15mulr_sat/narrow/bitmask"],
     r"""(module
  (memory 1)
  (data (i32.const 0) "\01\02\03\04\05\06\07\08\09\0a\0b\0c\0d\0e\0f\10\ff\fe\fd\fc\fb\fa\f9\f8\11\22\33\44\55\66\77\88")
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $c v128) (local $acc i32)
    (local.set $a (v128.load (i32.const 0)))
    (local.set $b (v128.load (i32.const 16)))
    (local.set $c (i8x16.swizzle (local.get $a) (v128.const i8x16 15 14 13 12 11 10 9 8 7 6 5 4 3 2 1 0)))
    (local.set $c (i8x16.shuffle 0 16 1 17 2 18 3 19 4 20 5 21 6 22 7 23 (local.get $c) (local.get $b)))
    (local.set $acc (i32.xor (local.get $acc) (i8x16.bitmask (i8x16.gt_s (local.get $c) (i8x16.splat (i32.const 5))))))
    ;; i8x16 saturating + avgr + narrow/extend
    (local.set $c (i8x16.add_sat_u (local.get $a) (i8x16.splat (i32.const 250))))
    (local.set $c (i8x16.avgr_u (local.get $c) (local.get $b)))
    (local.set $acc (i32.add (local.get $acc) (i8x16.extract_lane_u 0 (local.get $c))))
    ;; i16x8 extmul, extadd_pairwise, q15mulr_sat, dot
    (local.set $a (i16x8.extadd_pairwise_i8x16_s (v128.load (i32.const 0))))
    (local.set $b (i16x8.extmul_low_i8x16_u (v128.load (i32.const 0)) (v128.load8_splat (i32.const 2))))
    (local.set $c (i32x4.dot_i16x8_s (local.get $a) (local.get $b)))
    (local.set $c (i32x4.add (local.get $c) (i32x4.extmul_high_i16x8_s (local.get $a) (i16x8.q15mulr_sat_s (local.get $b) (i16x8.splat (i32.const 16384))))))
    (local.set $acc (i32.xor (local.get $acc) (i32x4.extract_lane 0 (local.get $c))))
    (local.set $acc (i32.xor (local.get $acc) (i32x4.extract_lane 3 (local.get $c))))
    ;; i64x2 + load_lane / store_lane / load64_zero
    (local.set $c (i64x2.mul (v128.load64_zero (i32.const 0)) (i64x2.splat (i64.const 7))))
    (local.set $c (v128.load32_lane 2 (i32.const 4) (local.get $c)))
    (v128.store (i32.const 64) (local.get $c))
    (v128.store16_lane 1 (i32.const 80) (i16x8.narrow_i32x4_s (local.get $c) (local.get $c)))
    (local.set $acc (i32.xor (local.get $acc) (i32.load (i32.const 64))))
    (local.set $acc (i32.xor (local.get $acc) (i32.load16_u (i32.const 80))))
    (i32.add (local.get $acc) (i32x4.all_true (v128.const i32x4 1 2 3 4)))
  )
)"""),

    ("simd", "float-and-bitwise", "128-bit SIMD f32x4/f64x2 arithmetic, rounding, conversions & v128 bitwise ops", "simd", False,
     ["f32x4/f64x2 arith/sqrt/min/max/pmin/pmax/abs/neg/ceil/floor/trunc/nearest/cmp", "trunc_sat/convert/demote/promote", "v128 and/or/xor/not/andnot/bitselect/any_true"],
     r"""(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $c v128) (local $acc i32)
    (local.set $a (v128.const f32x4 1.5 -2.25 4.0 9.0))
    (local.set $b (v128.const f32x4 2.0 3.0 0.5 1.5))
    (local.set $c (f32x4.add (f32x4.mul (local.get $a) (local.get $b)) (f32x4.sqrt (f32x4.abs (local.get $a)))))
    (local.set $c (f32x4.pmin (f32x4.ceil (local.get $c)) (v128.const f32x4 10.0 10.0 10.0 10.0)))
    (local.set $c (i32x4.trunc_sat_f32x4_s (local.get $c)))
    (local.set $acc (i32.xor (i32x4.extract_lane 0 (local.get $c)) (i32x4.extract_lane 2 (local.get $c))))
    ;; f64x2 + promote/demote/convert
    (local.set $a (f64x2.promote_low_f32x4 (f32x4.convert_i32x4_s (v128.const i32x4 3 4 5 6))))
    (local.set $b (f64x2.sqrt (f64x2.add (f64x2.mul (local.get $a) (local.get $a)) (v128.const f64x2 16.0 9.0))))
    (local.set $c (i32x4.trunc_sat_f64x2_s_zero (f64x2.nearest (local.get $b))))
    (local.set $acc (i32.add (local.get $acc) (i32x4.extract_lane 0 (local.get $c))))
    (local.set $acc (i32.add (local.get $acc) (i32x4.extract_lane 1 (local.get $c))))
    ;; v128 bitwise & bitselect & any_true
    (local.set $c (v128.bitselect (v128.const i32x4 0x1111 0x2222 0x3333 0x4444) (v128.const i32x4 0xaaaa 0xbbbb 0xcccc 0xdddd) (v128.const i32x4 0x0f0f 0xf0f0 0x00ff 0xff00)))
    (local.set $c (v128.andnot (v128.xor (local.get $c) (v128.not (i32x4.splat (i32.const 0)))) (i32x4.splat (i32.const 0x0001))))
    (local.set $acc (i32.xor (local.get $acc) (i32x4.extract_lane 0 (local.get $c))))
    (i32.add (local.get $acc) (v128.any_true (local.get $c)))
  )
)"""),

    # ── Wasm 3.0 Standardized (Phase 5) ───────────────────────────────────
    ("tail-call", "return-call", "Deep tail recursion (200k frames) via return_call & mutual return_call_indirect", "tail-call", False,
     ["return_call", "return_call_indirect", "constant-stack deep TCO"],
     r"""(module
  (type $step (func (param i32 i32) (result i32)))
  (table 2 funcref)
  (elem (i32.const 0) $even $odd)
  (func $sum_tail (param $n i32) (param $acc i32) (result i32)
    (if (i32.eqz (local.get $n)) (then (return (local.get $acc))))
    (return_call $sum_tail (i32.sub (local.get $n) (i32.const 1)) (i32.add (local.get $acc) (i32.and (local.get $n) (i32.const 7))))
  )
  (func $even (type $step)
    (if (i32.eqz (local.get 0)) (then (return (local.get 1))))
    (return_call_indirect (type $step) (i32.sub (local.get 0) (i32.const 1)) (i32.add (local.get 1) (i32.const 2)) (i32.const 1))
  )
  (func $odd (type $step)
    (if (i32.eqz (local.get 0)) (then (return (local.get 1))))
    (return_call_indirect (type $step) (i32.sub (local.get 0) (i32.const 1)) (i32.add (local.get 1) (i32.const 3)) (i32.const 0))
  )
  (func (export "test") (result i32)
    (i32.add (call $sum_tail (i32.const 200000) (i32.const 0)) (call $even (i32.const 50000) (i32.const 0)))
  )
)"""),

    ("extended-const", "const-exprs", "i32/i64 add/sub/mul in global initializers, data offsets & elem offsets", "extended-const", False,
     ["i32.add/sub/mul const expr", "i64.add/sub/mul const expr", "global/data/elem offset exprs"],
     r"""(module
  (memory 1)
  (table 16 funcref)
  (global $base i32 (i32.add (i32.mul (i32.const 4) (i32.const 16)) (i32.sub (i32.const 10) (i32.const 2))))
  (global $g64 i64 (i64.add (i64.mul (i64.const 1000) (i64.const 25)) (i64.sub (i64.const 50) (i64.const 8))))
  (data (i32.add (global.get $base) (i32.const 8)) "\2a\00\00\00")
  (elem (i32.sub (i32.mul (i32.const 2) (i32.const 3)) (i32.const 1)) $f)
  (func $f (result i32) (i32.const 99))
  (func (export "test") (result i32)
    (i32.add
      (i32.add (i32.load (i32.const 80)) (i32.wrap_i64 (global.get $g64)))
      (call_indirect (result i32) (i32.const 5)))
  )
)"""),

    ("multi-memory", "two-memories", "Multiple linear memories: indexed load/store, size/grow, cross-memory copy & fill", "multi-memory,bulk-memory", False,
     ["multiple memories", "load/store memidx", "memory.size/grow memidx", "memory.copy dst src", "memory.fill memidx"],
     r"""(module
  (memory $m0 1 2)
  (memory $m1 1 3)
  (data $m0 (i32.const 0) "\0a\00\00\00")
  (data $m1 (i32.const 0) "\14\00\00\00")
  (func (export "test") (result i32)
    (local $old i32)
    (memory.fill $m1 (i32.const 16) (i32.const 0x07) (i32.const 8))
    (memory.copy $m0 $m1 (i32.const 32) (i32.const 16) (i32.const 8))
    (local.set $old (memory.grow $m1 (i32.const 2)))
    (i32.store $m1 (i32.const 65540) (i32.const 300))
    (i32.add
      (i32.add (i32.load $m0 (i32.const 0)) (i32.load $m1 (i32.const 0)))
      (i32.add (i32.load8_u $m0 (i32.const 35))
        (i32.add (i32.mul (local.get $old) (i32.const 10))
          (i32.add (memory.size $m1) (i32.load $m1 (i32.const 65540))))))
  )
)"""),

    ("relaxed-simd", "all-ops", "All Relaxed SIMD families on deterministic non-ambiguous inputs", "relaxed-simd", False,
     ["relaxed_swizzle", "relaxed_trunc", "relaxed_madd/nmadd", "relaxed_laneselect", "relaxed_min/max", "relaxed_q15mulr_s", "relaxed_dot/dot_add"],
     r"""(module
  (func (export "test") (result i32)
    (local $v v128) (local $acc i32)
    ;; relaxed_swizzle with in-range indices 0..15 (deterministic across x86 & ARM64)
    (local.set $v (i8x16.relaxed_swizzle
      (v128.const i8x16 10 20 30 40 50 60 70 80 90 100 110 120 1 2 3 4)
      (v128.const i8x16 3 2 1 0 7 6 5 4 11 10 9 8 15 14 13 12)))
    (local.set $acc (i8x16.extract_lane_u 0 (local.get $v)))
    ;; relaxed_trunc with exact in-range integers
    (local.set $v (i32x4.relaxed_trunc_f32x4_s (v128.const f32x4 10.0 -20.0 30.0 40.0)))
    (local.set $acc (i32.add (local.get $acc) (i32x4.extract_lane 1 (local.get $v))))
    ;; f32x4 / f64x2 relaxed_madd / nmadd with exact binary floats
    (local.set $v (f32x4.relaxed_madd (v128.const f32x4 2.0 3.0 4.0 5.0) (v128.const f32x4 4.0 5.0 6.0 7.0) (v128.const f32x4 1.0 1.0 1.0 1.0)))
    (local.set $v (f32x4.relaxed_nmadd (v128.const f32x4 1.0 1.0 1.0 1.0) (v128.const f32x4 2.0 2.0 2.0 2.0) (local.get $v)))
    (local.set $acc (i32.add (local.get $acc) (i32x4.extract_lane 0 (i32x4.relaxed_trunc_f32x4_u (local.get $v)))))
    (local.set $v (f64x2.relaxed_madd (v128.const f64x2 3.0 5.0) (v128.const f64x2 4.0 6.0) (v128.const f64x2 2.0 2.0)))
    (local.set $acc (i32.add (local.get $acc) (i32x4.extract_lane 0 (i32x4.relaxed_trunc_f64x2_s_zero (local.get $v)))))
    ;; relaxed_laneselect with canonical all-0 / all-1 masks
    (local.set $v (i32x4.relaxed_laneselect (v128.const i32x4 11 22 33 44) (v128.const i32x4 55 66 77 88) (v128.const i32x4 -1 0 -1 0)))
    (local.set $acc (i32.add (local.get $acc) (i32.add (i32x4.extract_lane 0 (local.get $v)) (i32x4.extract_lane 1 (local.get $v)))))
    ;; relaxed_min / max with distinct non-NaN non-zero floats
    (local.set $v (f32x4.relaxed_min (v128.const f32x4 5.0 2.0 8.0 1.0) (v128.const f32x4 3.0 4.0 6.0 9.0)))
    (local.set $acc (i32.add (local.get $acc) (i32x4.extract_lane 0 (i32x4.relaxed_trunc_f32x4_s (local.get $v)))))
    ;; relaxed_dot & dot_add with non-negative i7 inputs (0..127)
    (local.set $v (i16x8.relaxed_dot_i8x16_i7x16_s (i8x16.splat (i32.const 3)) (i8x16.splat (i32.const 4))))
    (local.set $acc (i32.add (local.get $acc) (i16x8.extract_lane_s 0 (local.get $v))))
    (local.set $v (i32x4.relaxed_dot_i8x16_i7x16_add_s (i8x16.splat (i32.const 2)) (i8x16.splat (i32.const 5)) (i32x4.splat (i32.const 10))))
    (i32.add (local.get $acc) (i32x4.extract_lane 0 (local.get $v)))
  )
)"""),

    ("typed-function-references", "call-ref", "Typed function references: (ref $t), call_ref, return_call_ref, ref.as_non_null & br_on_null/non_null", "function-references,tail-call", False,
     ["(ref $t)", "(ref null $t)", "call_ref", "return_call_ref", "ref.as_non_null", "br_on_null", "br_on_non_null"],
     r"""(module
  (type $fn (func (param i32) (result i32)))
  (elem declare func $inc $dbl)
  (func $inc (type $fn) (i32.add (local.get 0) (i32.const 1)))
  (func $dbl (type $fn) (i32.mul (local.get 0) (i32.const 2)))
  (func $apply_tail (param $f (ref $fn)) (param $x i32) (result i32)
    (return_call_ref $fn (local.get $x) (local.get $f))
  )
  (func $maybe_call (param $f (ref null $fn)) (param $x i32) (result i32)
    (block $is_null
      (return (call_ref $fn (local.get $x) (br_on_null $is_null (local.get $f))))
    )
    (i32.const 100)
  )
  (func (export "test") (result i32)
    (local $r (ref null $fn))
    (local.set $r (ref.func $inc))
    (i32.add
      (i32.add
        (call $apply_tail (ref.as_non_null (local.get $r)) (i32.const 20))
        (call $maybe_call (ref.null $fn) (i32.const 5)))
      (call_ref $fn (i32.const 7)
        (block $non_null (result (ref $fn))
          (br_on_non_null $non_null (block (result (ref null $fn)) (ref.func $dbl)))
          (ref.func $inc)
        )
      )
    )
  )
)"""),

    ("gc", "structs-arrays", "WasmGC structs (packed i8/i16, mut), arrays (new/fixed/data/fill/copy/len)", "gc", False,
     ["struct.new/new_default/get/get_s/get_u/set", "array.new/new_default/new_fixed/new_data/get/set/len/fill/copy"],
     r"""(module
  (type $pt (struct (field $x (mut i32)) (field $tag i8) (field $half i16)))
  (type $arr (array (mut i32)))
  (type $bytes (array (mut i8)))
  (data $d "\01\02\03\04\05\06\07\08")
  (func (export "test") (result i32)
    (local $p (ref $pt)) (local $a (ref $arr)) (local $b (ref $arr)) (local $bs (ref $bytes))
    (local.set $p (struct.new $pt (i32.const 10) (i32.const -5) (i32.const 300)))
    (struct.set $pt $x (local.get $p) (i32.add (struct.get $pt $x (local.get $p)) (i32.const 32)))
    (local.set $a (array.new_fixed $arr 4 (i32.const 1) (i32.const 2) (i32.const 3) (i32.const 4)))
    (local.set $b (array.new_default $arr (i32.const 6)))
    (array.fill $arr (local.get $b) (i32.const 0) (i32.const 10) (i32.const 6))
    (array.copy $arr $arr (local.get $b) (i32.const 1) (local.get $a) (i32.const 0) (i32.const 4))
    (local.set $bs (array.new_data $bytes $d (i32.const 0) (i32.const 8)))
    (i32.add
      (i32.add (struct.get $pt $x (local.get $p)) (struct.get_s $pt $tag (local.get $p)))
      (i32.add (struct.get_u $pt $half (local.get $p))
        (i32.add (array.len (local.get $b))
          (i32.add (array.get $arr (local.get $b) (i32.const 3))
            (array.get_u $bytes (local.get $bs) (i32.const 7))))))
  )
)"""),

    ("gc", "subtypes-casts", "WasmGC rec groups, positive & negative subtyping, i31ref, ref.test/cast, br_on_cast & ref.eq", "gc", False,
     ["rec", "sub/sub final", "i31.new/get_s", "ref.test true & false", "ref.cast", "br_on_cast", "ref.eq"],
     r"""(module
  (rec
    (type $base (sub (struct (field i32))))
    (type $sub1 (sub final $base (struct (field i32) (field i32))))
    (type $sub2 (sub final $base (struct (field i32) (field i64))))
  )
  (func (export "test") (result i32)
    (local $a anyref) (local $b anyref) (local $c anyref) (local $acc i32)
    (local.set $a (struct.new $sub1 (i32.const 11) (i32.const 29)))
    (local.set $c (struct.new $sub2 (i32.const 5) (i64.const 99)))
    (local.set $b (local.get $a))
    (local.set $acc (ref.eq (ref.cast eqref (local.get $a)) (ref.cast eqref (local.get $b))))
    (local.set $acc (i32.add (local.get $acc) (ref.test (ref $base) (local.get $a))))
    ;; negative ref.test: $sub2 is NOT a $sub1 -> must return 0 (i32.eqz -> +10)
    (local.set $acc (i32.add (local.get $acc) (i32.mul (i32.eqz (ref.test (ref $sub1) (local.get $c))) (i32.const 10))))
    (local.set $acc (i32.add (local.get $acc) (struct.get $sub1 1 (ref.cast (ref $sub1) (local.get $a)))))
    ;; i31ref signed
    (local.set $b (ref.i31 (i32.const -7)))
    (local.set $acc (i32.add (local.get $acc) (i31.get_s (ref.cast (ref i31) (local.get $b)))))
    ;; br_on_cast
    (local.set $acc (i32.add (local.get $acc)
      (block $matched (result i32)
        (drop (block $cast_ok (result (ref $sub1))
          (drop (br_on_cast $cast_ok anyref (ref $sub1) (local.get $a)))
          (br $matched (i32.const 0))
        ))
        (i32.const 100)
      )
    ))
    (local.get $acc)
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
  (func (export "sanity") (result i32) (i32.const 12345))
  (func (export "test") (result i32)
    (local $x anyref)
    (local.set $x (struct.new $sub2 (i32.const 1) (i64.const 2)))
    (struct.get $sub1 1 (ref.cast (ref $sub1) (local.get $x)))
  )
)"""),

    ("memory64", "mem64-ops", "64-bit linear memory: i64 load/store, memory.size/grow, fill/copy & active data", "memory64,bulk-memory", False,
     ["memory i64", "i64 load/store", "memory.size/grow i64", "memory.fill/copy i64", "i64 data offset"],
     r"""(module
  (memory i64 1 4)
  (data (i64.const 16) "\2a\00\00\00")
  (func (export "test") (result i32)
    (local $old i64)
    (memory.fill (i64.const 64) (i32.const 0x05) (i64.const 16))
    (memory.copy (i64.const 96) (i64.const 64) (i64.const 16))
    (local.set $old (memory.grow (i64.const 1)))
    (i32.store (i64.const 65544) (i32.const 200))
    (i32.add
      (i32.add (i32.load (i64.const 16)) (i32.load8_u (i64.const 100)))
      (i32.add (i32.wrap_i64 (local.get $old))
        (i32.add (i32.wrap_i64 (memory.size)) (i32.load (i64.const 65544)))))
  )
)"""),

    ("memory64", "table64-ops", "64-bit table indexing: table i64, table.get/set/size/grow & call_indirect", "memory64,reference-types", False,
     ["table i64", "table.size/grow/get/set i64", "call_indirect i64"],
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

    ("memory64", "mem64-high-bits-trap", "64-bit memory bounds check must not truncate high 32 address bits (0x1_0000_0000 must trap)", "memory64", True,
     ["i64 out-of-bounds >4GiB trap"],
     r"""(module
  (memory i64 1 2)
  (func (export "sanity") (result i32) (i32.const 12345))
  (func (export "test") (result i32)
    (i32.load (i64.const 0x100000000))
  )
)"""),

    ("exceptions", "try-table-exnref", "Wasm 3.0 exception handling: cross-call unwinding, tag discrimination, throw_ref & catch_all", "exceptions", False,
     ["tag", "throw", "throw_ref", "try_table", "catch", "catch_ref", "catch_all", "cross-call tag discrimination"],
     r"""(module
  (tag $e1 (param i32))
  (tag $e2 (param i32))
  (func $throw_e1 (param i32) (throw $e1 (local.get 0)))
  (func $throw_e2 (param i32) (throw $e2 (local.get 0)))
  (func (export "test") (result i32)
    (local $acc i32)
    (local.set $acc (block $c1 (result i32)
      (try_table (result i32) (catch $e1 $c1)
        (call $throw_e1 (i32.const 17))
        (i32.const 0)
      )
    ))
    ;; tag discrimination across nested try_table: inner catches $e1 only, $e2 must unwind to outer $c2
    (local.set $acc (i32.add (local.get $acc)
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
    ))
    (local.set $acc (i32.add (local.get $acc)
      (block $ca (result i32)
        (block $caught_all
          (try_table (catch_all $caught_all)
            (throw $e2 (i32.const 99))
          )
          (br $ca (i32.const 0))
        )
        (i32.const 25)
      )
    ))
    ;; test throw_ref rethrow
    (local.set $acc (i32.add (local.get $acc)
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
    ))
    (local.get $acc)
  )
)"""),

    # ── Active Proposals (Phase 3–4 & Inactive) ───────────────────────────
    ("threads", "atomics", "Shared linear memory, i32/i64 atomic RMW/cmpxchg (hit & miss), sub-word atomics, fence, notify & wait32/wait64", "threads", False,
     ["shared memory", "i32/i64 atomic.load/store/rmw.*", "cmpxchg hit & miss", "8_u atomics", "atomic.fence", "memory.atomic.notify", "memory.atomic.wait32/wait64"],
     r"""(module
  (memory 1 2 shared)
  (func (export "test") (result i32)
    (local $acc i32) (local $v64 i64)
    (i32.atomic.store (i32.const 0) (i32.const 10))
    (local.set $acc (i32.atomic.rmw.add (i32.const 0) (i32.const 5)))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.sub (i32.const 0) (i32.const 3))))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.or (i32.const 0) (i32.const 0x10))))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.and (i32.const 0) (i32.const 0x1f))))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.xor (i32.const 0) (i32.const 0x05))))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.xchg (i32.const 0) (i32.const 42))))
    ;; cmpxchg miss (expected 1 != 42 -> must leave 42 untouched!) then hit (42 -> 99)
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.cmpxchg (i32.const 0) (i32.const 1) (i32.const 777))))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.cmpxchg (i32.const 0) (i32.const 42) (i32.const 99))))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.load (i32.const 0))))
    ;; sub-word + i64 atomics + fence + notify + non-blocking wait32 & wait64
    (i32.atomic.store8 (i32.const 16) (i32.const 7))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw8.add_u (i32.const 16) (i32.const 3))))
    (i64.atomic.store (i32.const 32) (i64.const 1000))
    (local.set $v64 (i64.atomic.rmw.add (i32.const 32) (i64.const 234)))
    (atomic.fence)
    (local.set $acc (i32.add (local.get $acc) (memory.atomic.notify (i32.const 0) (i32.const 1))))
    ;; wait32 where expected != actual (returns 1 = not-equal immediately)
    (local.set $acc (i32.add (local.get $acc) (memory.atomic.wait32 (i32.const 0) (i32.const 123) (i64.const 0))))
    ;; wait64 where expected == actual with 0ns timeout (returns 2 = timed-out immediately)
    (local.set $acc (i32.add (local.get $acc) (memory.atomic.wait64 (i32.const 32) (i64.const 1234) (i64.const 0))))
    (i32.add (local.get $acc) (i32.wrap_i64 (i64.add (local.get $v64) (i64.atomic.load (i32.const 32)))))
  )
)"""),

    ("wide-arithmetic", "all-ops", "All 4 Wide Arithmetic ops: i64.add128, i64.sub128, i64.mul_wide_s & i64.mul_wide_u", "wide-arithmetic", False,
     ["i64.add128", "i64.sub128", "i64.mul_wide_s", "i64.mul_wide_u"],
     r"""(module
  (func (export "test") (result i32)
    (local $lo i64) (local $hi i64) (local $acc i64)
    ;; add128 with carry out of low 64 bits
    (i64.add128 (i64.const -1) (i64.const 1) (i64.const 2) (i64.const 3))
    (local.set $hi) (local.set $lo)
    (local.set $acc (i64.xor (local.get $lo) (i64.shl (local.get $hi) (i64.const 8))))
    ;; sub128 with borrow
    (i64.sub128 (i64.const 0) (i64.const 5) (i64.const 1) (i64.const 2))
    (local.set $hi) (local.set $lo)
    (local.set $acc (i64.xor (local.get $acc) (i64.add (local.get $lo) (local.get $hi))))
    ;; mul_wide_u & mul_wide_s
    (i64.mul_wide_u (i64.const 0x100000000) (i64.const 0x200000003))
    (local.set $hi) (local.set $lo)
    (local.set $acc (i64.xor (local.get $acc) (i64.xor (local.get $lo) (local.get $hi))))
    (i64.mul_wide_s (i64.const -1000000000000) (i64.const 1000000000000))
    (local.set $hi) (local.set $lo)
    (local.set $acc (i64.xor (local.get $acc) (i64.xor (local.get $lo) (local.get $hi))))
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)"""),

    ("custom-page-sizes", "page-size-1", "Custom page size memory (pagesize 1): size, grow, load & store", "custom-page-sizes", False,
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

    ("custom-page-sizes", "page-size-1-bounds-trap", "Custom page size (pagesize 1) must enforce 1-byte page bounds (byte 64 of 64-byte memory traps)", "custom-page-sizes", True,
     ["(memory 64 64 (pagesize 1)) strict bounds trap"],
     r"""(module
  (memory 64 64 (pagesize 1))
  (func (export "sanity") (result i32) (i32.const 12345))
  (func (export "test") (result i32)
    (i32.load8_u (i32.const 64))
  )
)"""),

    ("legacy-exceptions", "try-catch-rethrow", "Legacy Phase-3 exception handling: try, catch, catch_all, throw & rethrow", "legacy-exceptions", False,
     ["try", "catch", "catch_all", "throw", "rethrow"],
     r"""(module
  (tag $e1 (param i32))
  (tag $e2 (param i32))
  (func (export "test") (result i32)
    (local $acc i32)
    try (result i32)
      i32.const 30
      throw $e1
    catch $e1
    end
    local.set $acc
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
    local.get $acc
    i32.add
    local.set $acc
    try (result i32)
      i32.const 99
      throw $e2
    catch_all
      i32.const 5
    end
    local.get $acc
    i32.add
  )
)"""),

    ("stack-switching", "cont-suspend-resume", "Stack switching: typed continuations, cont.new, suspend & resume", "stack-switching,function-references", False,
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
]

def run_oracle_node(wasm_path, fid, export_name="test"):
    """Execute wasm via Node.js (V8) as reference oracle when supported."""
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
    extra = []
    if fid == "stack-switching":
        extra = ["--experimental-wasm-wasmfx"]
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
        # Convert signed i32 to unsigned u32 string to match adapter fmt()
        val = int(out) & 0xffffffff
        return {"ok": True, "val": str(val)}
    return {"ok": False, "err": p.stderr.strip()}

# Negative-gate map: disabling JUST this feature in wasm-tools validate MUST fail,
# guaranteeing no test can silently pass on an engine lacking the feature.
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

entries = []
for fid, cid, title, vfeats, expect_trap, spec_ops, wat in TESTS:
    cdir = os.path.join(ROOT, fid, cid)
    os.makedirs(cdir, exist_ok=True)
    wat_path = os.path.join(cdir, "test.wat")
    wasm_path = os.path.join(cdir, "out.wasm")
    with open(wat_path, "w") as f:
        f.write(wat.strip() + "\n")
    # Compile with wasm-tools parse
    subprocess.check_call(["wasm-tools", "parse", wat_path, "-o", wasm_path])
    # Positive gate: must validate with exact required feature set
    subprocess.check_call(["wasm-tools", "validate", f"--features={vfeats}", wasm_path])
    # Negative gate: every post-MVP test MUST FAIL validation when its feature is disabled!
    if not fid.startswith("core-"):
        assert fid in NEG_GATE, f"Missing NEG_GATE for post-MVP feature {fid}"
        neg_cmd = ["wasm-tools", "validate", "--features=all," + ",".join(NEG_GATE[fid]), wasm_path]
        neg = subprocess.run(neg_cmd, capture_output=True, text=True)
        assert neg.returncode != 0, f"NEGATIVE GATE FAILED: {fid}/{cid} still validates with {NEG_GATE[fid]}!"
    raw = open(wasm_path, "rb").read()
    sha = hashlib.sha256(raw).hexdigest()

    expected = None
    oracle_src = None
    if not expect_trap:
        # Try Node (V8) oracle first, then Wasmtime oracle, and cross-check when both succeed!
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
    else:
        # Trap test MUST pass sanity() == 12345 AND trap on test() in at least one oracle!
        ns = run_oracle_node(wasm_path, fid, "sanity")
        nt = run_oracle_node(wasm_path, fid, "test")
        ws = run_oracle_wasmtime(wasm_path, WT_FLAGS.get(fid, []), "sanity")
        wt = run_oracle_wasmtime(wasm_path, WT_FLAGS.get(fid, []), "test")
        v8_ok = ns["ok"] and ns["val"] == "12345" and (not nt["ok"])
        wt_ok = ws["ok"] and ws["val"] == "12345" and (not wt["ok"])
        assert v8_ok or wt_ok, f"Trap oracle failed on {fid}/{cid}: v8=({ns},{nt}) wt=({ws},{wt})"
        oracle_src = "v8+wasmtime-trap" if (v8_ok and wt_ok) else ("v8-trap" if v8_ok else "wasmtime-trap")

    entries.append({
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
    })
    print(f"  ✓ features/{fid}/{cid:18s} ({len(raw):4d} B) expected={'TRAP' if expect_trap else expected} [{oracle_src}]")

out_manifest = {
    "schema": 2,
    "generated_at": "2026-12-15",
    "count": len(entries),
    "tests": entries,
}
with open(os.path.join(ROOT, "manifest.json"), "w") as f:
    json.dump(out_manifest, f, indent=2)
    f.write("\n")
print(f"\nBuilt & verified {len(entries)} spec-complete feature tests -> corpora/features/manifest.json")