"""
Wasm 3.0 feature performance workloads (8 features, 45 workloads):
  - tail-call (5)
  - extended-const (3)
  - multi-memory (5)
  - relaxed-simd (6)
  - gc (10)
  - typed-function-references (5)
  - memory64 (6)
  - exceptions (5)
"""

WORKLOADS = [
    # ══════════════════════════════════════════════════════════════════════
    # 8. tail-call (5 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "tail-call",
        "case": "return-call-countdown",
        "name": "Deep return_call Self-Recursion",
        "kind": "instruction-stress",
        "description": "150,000-deep self tail-recursion via return_call computing a data-dependent hash with O(1) stack.",
        "validate_features": "tail-call",
        "spec_ops": ["return_call"],
        "wat": r"""(module
  (func $loop_rec (param $n i32) (param $acc i32) (result i32)
    (if (i32.eqz (local.get $n))
      (then (return (local.get $acc))))
    (return_call $loop_rec
      (i32.sub (local.get $n) (i32.const 1))
      (i32.xor (i32.mul (local.get $acc) (i32.const 16777619)) (local.get $n)))
  )
  (func (export "run") (result i32)
    (call $loop_rec (i32.const 150000) (i32.const 2166136261))
  )
)""",
    },
    {
        "feature": "tail-call",
        "case": "mutual-recursion-fsm",
        "name": "4-State Mutual-Recursion FSM via return_call",
        "kind": "real-world-kernel",
        "description": "4-state finite-state machine scanning a 64 KiB byte stream where every state transition is a mutual return_call.",
        "validate_features": "tail-call",
        "spec_ops": ["return_call (mutual)"],
        "wat": r"""(module
  (memory 1)
  (func $s0 (param $p i32) (param $end i32) (param $h i32) (result i32)
    (local $b i32)
    (if (i32.ge_u (local.get $p) (local.get $end)) (then (return (local.get $h))))
    (local.set $b (i32.load8_u (local.get $p)))
    (local.set $h (i32.add (i32.rotl (local.get $h) (i32.const 3)) (local.get $b)))
    (if (i32.and (local.get $b) (i32.const 1))
      (then (return_call $s1 (i32.add (local.get $p) (i32.const 1)) (local.get $end) (local.get $h))))
    (return_call $s2 (i32.add (local.get $p) (i32.const 1)) (local.get $end) (local.get $h))
  )
  (func $s1 (param $p i32) (param $end i32) (param $h i32) (result i32)
    (local $b i32)
    (if (i32.ge_u (local.get $p) (local.get $end)) (then (return (local.get $h))))
    (local.set $b (i32.load8_u (local.get $p)))
    (local.set $h (i32.xor (local.get $h) (i32.mul (local.get $b) (i32.const 31))))
    (if (i32.and (local.get $b) (i32.const 2))
      (then (return_call $s3 (i32.add (local.get $p) (i32.const 1)) (local.get $end) (local.get $h))))
    (return_call $s0 (i32.add (local.get $p) (i32.const 1)) (local.get $end) (local.get $h))
  )
  (func $s2 (param $p i32) (param $end i32) (param $h i32) (result i32)
    (local $b i32)
    (if (i32.ge_u (local.get $p) (local.get $end)) (then (return (local.get $h))))
    (local.set $b (i32.load8_u (local.get $p)))
    (local.set $h (i32.sub (local.get $h) (local.get $b)))
    (return_call $s3 (i32.add (local.get $p) (i32.const 1)) (local.get $end) (local.get $h))
  )
  (func $s3 (param $p i32) (param $end i32) (param $h i32) (result i32)
    (local $b i32)
    (if (i32.ge_u (local.get $p) (local.get $end)) (then (return (local.get $h))))
    (local.set $b (i32.load8_u (local.get $p)))
    (local.set $h (i32.xor (i32.rotr (local.get $h) (i32.const 5)) (local.get $b)))
    (return_call $s0 (i32.add (local.get $p) (i32.const 1)) (local.get $end) (local.get $h))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $x i32)
    (local.set $x (i32.const 0x42424242))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 65536)))
    )
    (call $s0 (i32.const 0) (i32.const 65536) (i32.const 1337))
  )
)""",
    },
    {
        "feature": "tail-call",
        "case": "bytecode-vm-threaded",
        "name": "Direct-Threaded Bytecode VM (return_call_indirect)",
        "kind": "real-world-kernel",
        "description": "Mini stack/register bytecode interpreter executing 120k instructions via direct-threaded return_call_indirect dispatch.",
        "validate_features": "tail-call",
        "spec_ops": ["return_call_indirect"],
        "wat": r"""(module
  (memory 1)
  (type $op (func (param i32 i32 i32 i32) (result i32)))
  (table 8 funcref)
  (elem (i32.const 0) func $op_halt $op_add $op_xor $op_rot $op_mul $op_sub $op_swap $op_jnz)

  (func $op_halt (type $op) (param $pc i32) (param $a i32) (param $b i32) (param $cnt i32) (result i32)
    (i32.xor (local.get $a) (local.get $b))
  )
  (func $op_add (type $op) (param $pc i32) (param $a i32) (param $b i32) (param $cnt i32) (result i32)
    (local.set $a (i32.add (local.get $a) (i32.add (local.get $b) (i32.const 7))))
    (local.set $pc (i32.add (local.get $pc) (i32.const 1)))
    (return_call_indirect (type $op) (local.get $pc) (local.get $a) (local.get $b) (local.get $cnt) (i32.load8_u (local.get $pc)))
  )
  (func $op_xor (type $op) (param $pc i32) (param $a i32) (param $b i32) (param $cnt i32) (result i32)
    (local.set $b (i32.xor (local.get $b) (local.get $a)))
    (local.set $pc (i32.add (local.get $pc) (i32.const 1)))
    (return_call_indirect (type $op) (local.get $pc) (local.get $a) (local.get $b) (local.get $cnt) (i32.load8_u (local.get $pc)))
  )
  (func $op_rot (type $op) (param $pc i32) (param $a i32) (param $b i32) (param $cnt i32) (result i32)
    (local.set $a (i32.rotl (local.get $a) (i32.const 5)))
    (local.set $pc (i32.add (local.get $pc) (i32.const 1)))
    (return_call_indirect (type $op) (local.get $pc) (local.get $a) (local.get $b) (local.get $cnt) (i32.load8_u (local.get $pc)))
  )
  (func $op_mul (type $op) (param $pc i32) (param $a i32) (param $b i32) (param $cnt i32) (result i32)
    (local.set $b (i32.mul (local.get $b) (i32.const 31)))
    (local.set $pc (i32.add (local.get $pc) (i32.const 1)))
    (return_call_indirect (type $op) (local.get $pc) (local.get $a) (local.get $b) (local.get $cnt) (i32.load8_u (local.get $pc)))
  )
  (func $op_sub (type $op) (param $pc i32) (param $a i32) (param $b i32) (param $cnt i32) (result i32)
    (local.set $a (i32.sub (local.get $a) (i32.const 13)))
    (local.set $pc (i32.add (local.get $pc) (i32.const 1)))
    (return_call_indirect (type $op) (local.get $pc) (local.get $a) (local.get $b) (local.get $cnt) (i32.load8_u (local.get $pc)))
  )
  (func $op_swap (type $op) (param $pc i32) (param $a i32) (param $b i32) (param $cnt i32) (result i32)
    (local.set $pc (i32.add (local.get $pc) (i32.const 1)))
    (return_call_indirect (type $op) (local.get $pc) (local.get $b) (local.get $a) (local.get $cnt) (i32.load8_u (local.get $pc)))
  )
  (func $op_jnz (type $op) (param $pc i32) (param $a i32) (param $b i32) (param $cnt i32) (result i32)
    (local.set $cnt (i32.sub (local.get $cnt) (i32.const 1)))
    (if (i32.gt_s (local.get $cnt) (i32.const 0))
      (then (return_call_indirect (type $op) (i32.const 0) (local.get $a) (local.get $b) (local.get $cnt) (i32.load8_u (i32.const 0)))))
    (return_call $op_halt (local.get $pc) (local.get $a) (local.get $b) (local.get $cnt))
  )

  (func (export "run") (result i32)
    ;; Program: 12-opcode loop body + jnz + halt
    (i32.store8 (i32.const 0) (i32.const 1))
    (i32.store8 (i32.const 1) (i32.const 2))
    (i32.store8 (i32.const 2) (i32.const 3))
    (i32.store8 (i32.const 3) (i32.const 4))
    (i32.store8 (i32.const 4) (i32.const 5))
    (i32.store8 (i32.const 5) (i32.const 6))
    (i32.store8 (i32.const 6) (i32.const 1))
    (i32.store8 (i32.const 7) (i32.const 3))
    (i32.store8 (i32.const 8) (i32.const 2))
    (i32.store8 (i32.const 9) (i32.const 5))
    (i32.store8 (i32.const 10) (i32.const 6))
    (i32.store8 (i32.const 11) (i32.const 7))
    (i32.store8 (i32.const 12) (i32.const 0))
    (call_indirect (type $op) (i32.const 0) (i32.const 12345) (i32.const 67890) (i32.const 10000) (i32.load8_u (i32.const 0)))
  )
)""",
    },
    {
        "feature": "tail-call",
        "case": "cps-accumulator-fold",
        "name": "CPS Multi-Argument Accumulator Fold",
        "kind": "real-world-kernel",
        "description": "Continuation-passing fold over an 8-parameter state tuple via return_call, stressing tail-call argument shuffling.",
        "validate_features": "tail-call",
        "spec_ops": ["return_call (8 params)"],
        "wat": r"""(module
  (func $step (param $n i32) (param $a i32) (param $b i32) (param $c i32) (param $d i32) (param $e i32) (param $f i32) (param $g i32) (result i32)
    (if (i32.eqz (local.get $n))
      (then
        (return (i32.xor (i32.add (local.get $a) (local.get $b))
                  (i32.xor (i32.add (local.get $c) (local.get $d))
                    (i32.xor (i32.add (local.get $e) (local.get $f)) (local.get $g)))))))
    ;; Permute all 7 state lanes in the tail call
    (return_call $step
      (i32.sub (local.get $n) (i32.const 1))
      (i32.add (local.get $b) (local.get $g))
      (i32.xor (local.get $c) (local.get $a))
      (i32.rotl (local.get $d) (i32.const 3))
      (i32.add (local.get $e) (local.get $n))
      (i32.xor (local.get $f) (local.get $b))
      (i32.sub (local.get $g) (local.get $c))
      (i32.add (local.get $a) (i32.const 17)))
  )
  (func (export "run") (result i32)
    (call $step (i32.const 500000) (i32.const 1) (i32.const 2) (i32.const 3) (i32.const 4) (i32.const 5) (i32.const 6) (i32.const 7))
  )
)""",
    },
    {
        "feature": "tail-call",
        "case": "tail-call-multi-value",
        "name": "Multi-Value return_call Chain",
        "kind": "instruction-stress",
        "description": "Tail-call chain combining return_call with multi-value (result i64 i64) returns.",
        "validate_features": "tail-call,multi-value",
        "spec_ops": ["return_call", "func (result i64 i64)"],
        "wat": r"""(module
  (func $chain (param $n i32) (param $x i64) (param $y i64) (result i64 i64)
    (if (i32.eqz (local.get $n))
      (then (return (local.get $x) (local.get $y))))
    (return_call $chain
      (i32.sub (local.get $n) (i32.const 1))
      (i64.xor (i64.rotl (local.get $x) (i64.const 5)) (local.get $y))
      (i64.add (local.get $y) (i64.mul (local.get $x) (i64.const 3))))
  )
  (func (export "run") (result i32)
    (local $a i64) (local $b i64)
    (call $chain (i32.const 400000) (i64.const 0x123456789abcdef) (i64.const 0xfedcba987654321))
    (local.set $b) (local.set $a)
    (i32.xor (i32.wrap_i64 (local.get $a)) (i32.wrap_i64 (local.get $b)))
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 9. extended-const (3 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "extended-const",
        "case": "const-expr-global-chain",
        "name": "Extended-Const Global Chain & Verification",
        "kind": "instruction-stress",
        "description": "Defines 24 chained globals initialized with i32.add/sub/mul and i64.add/mul extended-const expressions and folds them at runtime.",
        "validate_features": "extended-const",
        "spec_ops": ["global (i32.add)", "global (i32.sub)", "global (i32.mul)", "global (i64.add)", "global (i64.mul)"],
        "wat": r"""(module
  (global $base i32 (i32.const 1024))
  (global $stride i32 (i32.const 48))
  (global $g0 i32 (i32.add (global.get $base) (i32.mul (global.get $stride) (i32.const 1))))
  (global $g1 i32 (i32.add (global.get $base) (i32.mul (global.get $stride) (i32.const 2))))
  (global $g2 i32 (i32.sub (i32.mul (global.get $base) (i32.const 3)) (global.get $stride)))
  (global $g3 i32 (i32.add (i32.mul (global.get $stride) (i32.const 7)) (i32.const 19)))
  (global $b64 i64 (i64.const 0x100000003))
  (global $k64 i64 (i64.add (i64.mul (global.get $b64) (i64.const 5)) (i64.const 17)))
  (global $m64 i64 (i64.sub (i64.mul (global.get $b64) (i64.const 13)) (i64.const 7)))

  (func (export "run") (result i32)
    (local $i i32) (local $acc i64)
    (local.set $acc (i64.add (global.get $k64) (global.get $m64)))
    (loop $L
      (local.set $acc (i64.xor (i64.rotl (local.get $acc) (i64.const 3))
        (i64.extend_i32_u (i32.add (i32.add (global.get $g0) (global.get $g1))
          (i32.xor (global.get $g2) (i32.add (global.get $g3) (local.get $i)))))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 250000)))
    )
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)""",
    },
    {
        "feature": "extended-const",
        "case": "relocated-data-segments",
        "name": "Relocated Data Segments via Extended-Const Offsets",
        "kind": "real-world-kernel",
        "description": "Places multiple data segments using i32.add/i32.mul extended-const offset expressions (PIC relocation pattern) and hashes the laid-out memory.",
        "validate_features": "extended-const",
        "spec_ops": ["data (i32.add (i32.mul ...))"],
        "wat": r"""(module
  (memory 1)
  (global $img_base i32 (i32.const 256))
  (global $slot i32 (i32.const 64))
  (data (i32.add (global.get $img_base) (i32.mul (global.get $slot) (i32.const 0)))
    "\10\11\12\13\14\15\16\17\18\19\1a\1b\1c\1d\1e\1f")
  (data (i32.add (global.get $img_base) (i32.mul (global.get $slot) (i32.const 1)))
    "\20\21\22\23\24\25\26\27\28\29\2a\2b\2c\2d\2e\2f")
  (data (i32.add (global.get $img_base) (i32.mul (global.get $slot) (i32.const 2)))
    "\30\31\32\33\34\35\36\37\38\39\3a\3b\3c\3d\3e\3f")
  (data (i32.add (global.get $img_base) (i32.mul (global.get $slot) (i32.const 3)))
    "\40\41\42\43\44\45\46\47\48\49\4a\4b\4c\4d\4e\4f")

  (func (export "run") (result i32)
    (local $pass i32) (local $i i32) (local $h i32)
    (local.set $h (i32.const 2166136261))
    (loop $outer
      (local.set $i (global.get $img_base))
      (loop $inner
        (local.set $h (i32.mul (i32.xor (local.get $h) (i32.load (local.get $i))) (i32.const 16777619)))
        (local.set $i (i32.add (local.get $i) (i32.const 4)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 512)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 3500)))
    )
    (local.get $h)
  )
)""",
    },
    {
        "feature": "extended-const",
        "case": "computed-elem-dispatch",
        "name": "Computed Elem Table Offsets & Dispatch",
        "kind": "real-world-kernel",
        "description": "Places function table segments at extended-const computed offsets and dispatches calls through the relocated table.",
        "validate_features": "extended-const",
        "spec_ops": ["elem (i32.add (i32.mul ...))"],
        "wat": r"""(module
  (type $fn (func (param i32) (result i32)))
  (global $tbase i32 (i32.const 4))
  (global $tstep i32 (i32.const 4))
  (table 16 funcref)
  (elem (i32.add (global.get $tbase) (i32.mul (global.get $tstep) (i32.const 0))) func $f0 $f1 $f2 $f3)
  (elem (i32.add (global.get $tbase) (i32.mul (global.get $tstep) (i32.const 1))) func $f3 $f2 $f1 $f0)
  (func $f0 (type $fn) (i32.add (local.get 0) (i32.const 5)))
  (func $f1 (type $fn) (i32.xor (local.get 0) (i32.const 0x37)))
  (func $f2 (type $fn) (i32.mul (local.get 0) (i32.const 3)))
  (func $f3 (type $fn) (i32.sub (local.get 0) (i32.const 9)))

  (func (export "run") (result i32)
    (local $i i32) (local $acc i32)
    (local.set $acc (i32.const 19))
    (loop $L
      (local.set $acc (call_indirect (type $fn) (local.get $acc) (i32.add (i32.const 4) (i32.and (local.get $i) (i32.const 7)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 350000)))
    )
    (local.get $acc)
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 10. multi-memory (5 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "multi-memory",
        "case": "cross-mem-bulk-copy",
        "name": "Cross-Memory Bulk memory.copy Bandwidth",
        "kind": "instruction-stress",
        "description": "Ping-pong 64 KiB memory.copy transfers between two separate linear memories ($m0 and $m1).",
        "validate_features": "multi-memory,bulk-memory",
        "spec_ops": ["multiple memories", "memory.copy $dst $src"],
        "wat": r"""(module
  (memory $m0 2)
  (memory $m1 2)
  (func (export "run") (result i32)
    (local $i i32) (local $chk i32)
    (loop $init
      (i32.store $m0 (local.get $i) (i32.mul (local.get $i) (i32.const 2654435761)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 65536)))
    )
    (local.set $i (i32.const 0))
    (loop $L
      (memory.copy $m1 $m0 (i32.const 0) (i32.const 0) (i32.const 65536))
      (i32.store $m1 (i32.const 0) (i32.add (i32.load $m1 (i32.const 0)) (local.get $i)))
      (memory.copy $m0 $m1 (i32.const 0) (i32.const 0) (i32.const 65536))
      (local.set $chk (i32.xor (local.get $chk) (i32.load $m0 (i32.and (i32.mul (local.get $i) (i32.const 1021)) (i32.const 65532)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 120)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "multi-memory",
        "case": "dual-mem-stream-filter",
        "name": "Dual-Memory Stream Filter & Transform",
        "kind": "real-world-kernel",
        "description": "Streams 8192 records from input memory $in, filters by predicate, transforms and writes compact output into $out across 32 passes.",
        "validate_features": "multi-memory",
        "spec_ops": ["i32.load $in", "i32.store $out"],
        "wat": r"""(module
  (memory $in 1)
  (memory $out 1)
  (func (export "run") (result i32)
    (local $i i32) (local $w i32) (local $x i32) (local $v i32) (local $pass i32) (local $chk i32)
    (local.set $x (i32.const 0x13572468))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store $in (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (local.set $w (i32.const 0))
      (loop $inner
        (local.set $v (i32.load $in (local.get $i)))
        (if (i32.and (local.get $v) (i32.const 1))
          (then
            (i32.store $out (local.get $w) (i32.xor (local.get $v) (local.get $pass)))
            (local.set $w (i32.add (local.get $w) (i32.const 4)))))
        (local.set $i (i32.add (local.get $i) (i32.const 4)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $chk (i32.add (i32.rotl (local.get $chk) (i32.const 1)) (i32.add (local.get $w) (i32.load $out (i32.sub (local.get $w) (i32.const 4))))))
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 96)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "multi-memory",
        "case": "triple-mem-soa-join",
        "name": "3-Memory Columnar Join (Keys / Values / Output)",
        "kind": "real-world-kernel",
        "description": "Columnar join across 3 separate memories: keys in $keys, lookup table in $vals, joined output in $dst.",
        "validate_features": "multi-memory",
        "spec_ops": ["3 memories", "i32.load $keys", "i32.load $vals", "i32.store $dst"],
        "wat": r"""(module
  (memory $keys 1)
  (memory $vals 1)
  (memory $dst 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $k i32) (local $v i32) (local $pass i32) (local $sum i32)
    (local.set $x (i32.const 0x99887766))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store $keys (local.get $i) (i32.and (i32.shr_u (local.get $x) (i32.const 16)) (i32.const 4095)))
      (i32.store $vals (local.get $i) (i32.xor (local.get $x) (i32.const 0x55aa55aa)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 16384)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $k (i32.load $keys (local.get $i)))
        (local.set $v (i32.load $vals (i32.shl (local.get $k) (i32.const 2))))
        (i32.store $dst (local.get $i) (i32.add (local.get $v) (local.get $pass)))
        (local.set $sum (i32.xor (local.get $sum) (local.get $v)))
        (local.set $i (i32.add (local.get $i) (i32.const 4)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 16384)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 160)))
    )
    (i32.xor (local.get $sum) (i32.load $dst (i32.const 16380)))
  )
)""",
    },
    {
        "feature": "multi-memory",
        "case": "mem-sandbox-checksum",
        "name": "Isolated Untrusted Buffer Validator",
        "kind": "real-world-kernel",
        "description": "Validates byte ranges in an untrusted memory $untrusted and computes CRC/FNV into a separate private memory $priv.",
        "validate_features": "multi-memory",
        "spec_ops": ["i32.load8_u $untrusted", "i32.store $priv"],
        "wat": r"""(module
  (memory $priv 1)
  (memory $untrusted 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $b i32) (local $h i32) (local $pass i32)
    (local.set $x (i32.const 0x33445566))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store $untrusted (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 16384)))
    )
    (local.set $h (i32.const 2166136261))
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $b (i32.load8_u $untrusted (local.get $i)))
        (local.set $h (i32.mul (i32.xor (local.get $h) (local.get $b)) (i32.const 16777619)))
        (if (i32.eqz (i32.and (local.get $i) (i32.const 15)))
          (then (i32.store $priv (i32.shr_u (local.get $i) (i32.const 2)) (local.get $h))))
        (local.set $i (i32.add (local.get $i) (i32.const 1)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 16384)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 17)))
    )
    (i32.xor (local.get $h) (i32.load $priv (i32.const 4092)))
  )
)""",
    },
    {
        "feature": "multi-memory",
        "case": "quad-mem-interleaved-access",
        "name": "4-Memory Interleaved Load/Store Pressure",
        "kind": "instruction-stress",
        "description": "Interleaves i32.load/i32.store across 4 distinct linear memories in a single hot loop to stress memory-base register caching.",
        "validate_features": "multi-memory",
        "spec_ops": ["4 memories", "i32.load $m0..$m3", "i32.store $m0..$m3"],
        "wat": r"""(module
  (memory $m0 1)
  (memory $m1 1)
  (memory $m2 1)
  (memory $m3 1)
  (func (export "run") (result i32)
    (local $i i32) (local $pass i32) (local $a i32) (local $b i32) (local $c i32) (local $d i32) (local $acc i32)
    (loop $init
      (i32.store $m0 (local.get $i) (i32.add (local.get $i) (i32.const 1)))
      (i32.store $m1 (local.get $i) (i32.add (local.get $i) (i32.const 2)))
      (i32.store $m2 (local.get $i) (i32.add (local.get $i) (i32.const 3)))
      (i32.store $m3 (local.get $i) (i32.add (local.get $i) (i32.const 4)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 16384)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $a (i32.load $m0 (local.get $i)))
        (local.set $b (i32.load $m1 (local.get $i)))
        (local.set $c (i32.load $m2 (local.get $i)))
        (local.set $d (i32.load $m3 (local.get $i)))
        (i32.store $m0 (local.get $i) (i32.xor (local.get $a) (local.get $b)))
        (i32.store $m1 (local.get $i) (i32.add (local.get $b) (local.get $c)))
        (i32.store $m2 (local.get $i) (i32.xor (local.get $c) (local.get $d)))
        (i32.store $m3 (local.get $i) (i32.add (local.get $d) (local.get $a)))
        (local.set $acc (i32.add (local.get $acc) (i32.xor (local.get $a) (local.get $d))))
        (local.set $i (i32.add (local.get $i) (i32.const 4)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 16384)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 120)))
    )
    (local.get $acc)
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 11. relaxed-simd (6 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "relaxed-simd",
        "case": "f32x4-fma-gemm",
        "name": "Relaxed SIMD f32x4 FMA 4x4 GEMM",
        "kind": "real-world-kernel",
        "description": "Batch 4x4 float32 matrix-vector multiply using f32x4.relaxed_madd and f32x4.relaxed_nmadd fused multiply-add.",
        "validate_features": "simd,relaxed-simd",
        "spec_ops": ["f32x4.relaxed_madd", "f32x4.relaxed_nmadd"],
        "wat": r"""(module
  (memory 2)
  (func (export "run") (result i32)
    (local $i i32) (local $pass i32) (local $x i32)
    (local $c0 v128) (local $c1 v128) (local $c2 v128) (local $c3 v128)
    (local $v v128) (local $r v128) (local $acc v128)
    (local.set $c0 (v128.const f32x4 0.5 0.25 -0.125 0.0625))
    (local.set $c1 (v128.const f32x4 -0.125 0.5 0.25 0.0625))
    (local.set $c2 (v128.const f32x4 0.25 -0.125 0.5 0.0625))
    (local.set $c3 (v128.const f32x4 0.0625 0.0625 0.0625 0.5))
    ;; Use exact dyadic floats so FMA vs unfused rounding matches across architectures
    (local.set $x (i32.const 0x11223344))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (f32.store (local.get $i) (f32.mul (f32.convert_i32_s (i32.and (i32.shr_s (local.get $x) (i32.const 24)) (i32.const 15))) (f32.const 0.25)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (local.set $acc (v128.const f32x4 0.0 0.0 0.0 0.0))
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $v (v128.load (local.get $i)))
        (local.set $r (f32x4.mul (local.get $c0) (f32x4.splat (f32x4.extract_lane 0 (local.get $v)))))
        (local.set $r (f32x4.relaxed_madd (local.get $c1) (f32x4.splat (f32x4.extract_lane 1 (local.get $v))) (local.get $r)))
        (local.set $r (f32x4.relaxed_madd (local.get $c2) (f32x4.splat (f32x4.extract_lane 2 (local.get $v))) (local.get $r)))
        (local.set $r (f32x4.relaxed_nmadd (local.get $c3) (f32x4.splat (f32x4.extract_lane 3 (local.get $v))) (local.get $r)))
        (local.set $acc (f32x4.add (local.get $acc) (local.get $r)))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 64)))
    )
    (i32.trunc_sat_f32_s (f32.add (f32x4.extract_lane 0 (local.get $acc)) (f32x4.extract_lane 2 (local.get $acc))))
  )
)""",
    },
    {
        "feature": "relaxed-simd",
        "case": "f64x2-fma-poly",
        "name": "Relaxed SIMD f64x2 Horner Polynomial",
        "kind": "real-world-kernel",
        "description": "Evaluates a degree-5 polynomial over 2048 f64 pairs x 64 passes using f64x2.relaxed_madd.",
        "validate_features": "simd,relaxed-simd",
        "spec_ops": ["f64x2.relaxed_madd", "f64x2.relaxed_nmadd"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $pass i32) (local $x v128) (local $y v128) (local $acc v128)
    (local $c0 v128) (local $c1 v128) (local $c2 v128) (local $c3 v128) (local $c4 v128)
    (local.set $c0 (v128.const f64x2 0.25 0.25))
    (local.set $c1 (v128.const f64x2 0.5 0.5))
    (local.set $c2 (v128.const f64x2 0.125 0.125))
    (local.set $c3 (v128.const f64x2 0.5 0.5))
    (local.set $c4 (v128.const f64x2 1.0 1.0))
    ;; Exact small dyadic doubles in [-1, 1] for cross-ISA FMA determinism
    (loop $init
      (f64.store (i32.shl (local.get $i) (i32.const 3))
        (f64.mul (f64.convert_i32_s (i32.sub (i32.and (local.get $i) (i32.const 15)) (i32.const 8))) (f64.const 0.125)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 4096)))
    )
    (local.set $acc (v128.const f64x2 0.0 0.0))
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $x (v128.load (local.get $i)))
        (local.set $y (f64x2.relaxed_madd (local.get $c0) (local.get $x) (local.get $c1)))
        (local.set $y (f64x2.relaxed_madd (local.get $y) (local.get $x) (local.get $c2)))
        (local.set $y (f64x2.relaxed_nmadd (local.get $y) (local.get $x) (local.get $c3)))
        (local.set $y (f64x2.relaxed_madd (local.get $y) (local.get $x) (local.get $c4)))
        (local.set $acc (f64x2.add (local.get $acc) (local.get $y)))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 64)))
    )
    (i32.trunc_sat_f64_s (f64.add (f64x2.extract_lane 0 (local.get $acc)) (f64x2.extract_lane 1 (local.get $acc))))
  )
)""",
    },
    {
        "feature": "relaxed-simd",
        "case": "i8x16-relaxed-swizzle-lut",
        "name": "Relaxed SIMD i8x16.relaxed_swizzle Nibble LUT",
        "kind": "real-world-kernel",
        "description": "Vectorized nibble-table popcount over 32 KiB x 64 passes using i8x16.relaxed_swizzle (in-range indices [0..15] for cross-ISA determinism).",
        "validate_features": "simd,relaxed-simd",
        "spec_ops": ["i8x16.relaxed_swizzle"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $pass i32)
    (local $lut v128) (local $mask v128) (local $v v128) (local $p v128) (local $acc v128)
    (local.set $lut (v128.const i8x16 0 1 1 2 1 2 2 3 1 2 2 3 2 3 3 4))
    (local.set $mask (v128.const i8x16 15 15 15 15 15 15 15 15 15 15 15 15 15 15 15 15))
    (local.set $x (i32.const 0xcafebabe))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (local.set $acc (v128.const i32x4 0 0 0 0))
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $v (v128.load (local.get $i)))
        (local.set $p (i8x16.add
          (i8x16.relaxed_swizzle (local.get $lut) (v128.and (local.get $v) (local.get $mask)))
          (i8x16.relaxed_swizzle (local.get $lut) (v128.and (i8x16.shr_u (local.get $v) (i32.const 4)) (local.get $mask)))))
        (local.set $acc (i32x4.add (local.get $acc) (i32x4.extadd_pairwise_i16x8_u (i16x8.extadd_pairwise_i8x16_u (local.get $p)))))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 80)))
    )
    (i32.add
      (i32.add (i32x4.extract_lane 0 (local.get $acc)) (i32x4.extract_lane 1 (local.get $acc)))
      (i32.add (i32x4.extract_lane 2 (local.get $acc)) (i32x4.extract_lane 3 (local.get $acc))))
  )
)""",
    },
    {
        "feature": "relaxed-simd",
        "case": "i32x4-dot-i8x16-quantized",
        "name": "Quantized Int8 Neural-Net Dot Product",
        "kind": "real-world-kernel",
        "description": "Quantized int8/uint7 inference dot-product kernel using i32x4.relaxed_dot_i8x16_i7x16_add_s and i16x8.relaxed_dot_i8x16_i7x16_s.",
        "validate_features": "simd,relaxed-simd",
        "spec_ops": ["i32x4.relaxed_dot_i8x16_i7x16_add_s", "i16x8.relaxed_dot_i8x16_i7x16_s"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $pass i32)
    (local $a v128) (local $b v128) (local $acc v128) (local $acc16 v128)
    ;; A: signed i8 in [0..32768), B: non-negative i7 (0..127) in [32768..65536) for exact cross-ISA semantics
    (local.set $x (i32.const 0x77665544))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store (local.get $i) (local.get $x))
      (i32.store (i32.add (local.get $i) (i32.const 32768)) (i32.and (local.get $x) (i32.const 0x7f7f7f7f)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (local.set $acc (v128.const i32x4 0 0 0 0))
    (local.set $acc16 (v128.const i16x8 0 0 0 0 0 0 0 0))
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $a (v128.load (local.get $i)))
        (local.set $b (v128.load (i32.add (local.get $i) (i32.const 32768))))
        (local.set $acc (i32x4.relaxed_dot_i8x16_i7x16_add_s (local.get $a) (local.get $b) (local.get $acc)))
        (local.set $acc16 (i16x8.add (local.get $acc16) (i16x8.relaxed_dot_i8x16_i7x16_s (local.get $a) (local.get $b))))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 80)))
    )
    (i32.xor
      (i32.add (i32x4.extract_lane 0 (local.get $acc)) (i32x4.extract_lane 3 (local.get $acc)))
      (i16x8.extract_lane_s 0 (local.get $acc16)))
  )
)""",
    },
    {
        "feature": "relaxed-simd",
        "case": "f32x4-relaxed-minmax-clamp",
        "name": "Relaxed SIMD Fast Clamping & Truncation",
        "kind": "real-world-kernel",
        "description": "Fast non-NaN audio/image clamping and integer conversion using f32x4.relaxed_min, f32x4.relaxed_max, and i32x4.relaxed_trunc_f32x4_s.",
        "validate_features": "simd,relaxed-simd",
        "spec_ops": ["f32x4.relaxed_min", "f32x4.relaxed_max", "i32x4.relaxed_trunc_f32x4_s"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $pass i32)
    (local $v v128) (local $lo v128) (local $hi v128) (local $acc v128)
    (local.set $lo (v128.const f32x4 -1000.0 -1000.0 -1000.0 -1000.0))
    (local.set $hi (v128.const f32x4 1000.0 1000.0 1000.0 1000.0))
    (local.set $x (i32.const 0x2468ace0))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (f32.store (local.get $i) (f32.mul (f32.convert_i32_s (i32.shr_s (local.get $x) (i32.const 18))) (f32.const 0.25)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (local.set $acc (v128.const i32x4 0 0 0 0))
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $v (v128.load (local.get $i)))
        (local.set $v (f32x4.relaxed_min (local.get $hi) (f32x4.relaxed_max (local.get $lo) (local.get $v))))
        (local.set $acc (i32x4.add (local.get $acc) (i32x4.relaxed_trunc_f32x4_s (local.get $v))))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 96)))
    )
    (i32.xor
      (i32.add (i32x4.extract_lane 0 (local.get $acc)) (i32x4.extract_lane 1 (local.get $acc)))
      (i32.add (i32x4.extract_lane 2 (local.get $acc)) (i32x4.extract_lane 3 (local.get $acc))))
  )
)""",
    },
    {
        "feature": "relaxed-simd",
        "case": "v128-relaxed-laneselect-sort",
        "name": "Branchless Relaxed Laneselect Compare-Exchange",
        "kind": "instruction-stress",
        "description": "Vectorized branchless compare-exchange sorting network passes using i32x4.relaxed_laneselect and i32x4.gt_s.",
        "validate_features": "simd,relaxed-simd",
        "spec_ops": ["i32x4.relaxed_laneselect", "i32x4.gt_s"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $pass i32)
    (local $a v128) (local $b v128) (local $m v128) (local $lo v128) (local $hi v128) (local $chk i32)
    (local.set $x (i32.const 0x51525354))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $a (v128.load (local.get $i)))
        (local.set $b (v128.load (i32.add (local.get $i) (i32.const 16))))
        (local.set $m (i32x4.gt_s (local.get $a) (local.get $b)))
        (local.set $lo (i32x4.relaxed_laneselect (local.get $b) (local.get $a) (local.get $m)))
        (local.set $hi (i32x4.relaxed_laneselect (local.get $a) (local.get $b) (local.get $m)))
        (v128.store (local.get $i) (local.get $lo))
        (v128.store (i32.add (local.get $i) (i32.const 16)) (local.get $hi))
        (local.set $i (i32.add (local.get $i) (i32.const 32)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $chk (i32.xor (local.get $chk) (i32.load (i32.shl (local.get $pass) (i32.const 5)))))
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 500)))
    )
    (local.get $chk)
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 12. gc (10 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "gc",
        "case": "struct-alloc-churn",
        "name": "WasmGC Short-Lived Struct Allocation Churn",
        "kind": "instruction-stress",
        "description": "Allocates 100k short-lived 4-field GC structs in a tight loop to measure bump-pointer allocation and minor GC overhead.",
        "validate_features": "gc",
        "spec_ops": ["struct.new", "struct.get"],
        "wat": r"""(module
  (type $pt (struct (field i32) (field i32) (field i32) (field i32)))
  (func (export "run") (result i32)
    (local $i i32) (local $acc i32) (local $p (ref $pt))
    (loop $L
      (local.set $p (struct.new $pt
        (local.get $i)
        (i32.add (local.get $i) (local.get $acc))
        (i32.xor (local.get $i) (i32.const 0x5a5a))
        (i32.mul (local.get $i) (i32.const 3))))
      (local.set $acc (i32.xor (local.get $acc)
        (i32.add (struct.get $pt 1 (local.get $p)) (struct.get $pt 3 (local.get $p)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 350000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "gc",
        "case": "struct-field-get-set",
        "name": "WasmGC Mutable & Packed Struct Field Access",
        "kind": "instruction-stress",
        "description": "Hot mutation of i32, i64, and packed i8/i16 GC struct fields via struct.get, struct.set, struct.get_s, and struct.get_u.",
        "validate_features": "gc",
        "spec_ops": ["struct.get", "struct.set", "struct.get_s", "struct.get_u"],
        "wat": r"""(module
  (type $rec (struct (field (mut i32)) (field (mut i8)) (field (mut i16)) (field (mut i64))))
  (func (export "run") (result i32)
    (local $i i32) (local $r (ref $rec))
    (local.set $r (struct.new $rec (i32.const 17) (i32.const -5) (i32.const 300) (i64.const 1000)))
    (loop $L
      (struct.set $rec 0 (local.get $r) (i32.add (struct.get $rec 0 (local.get $r)) (struct.get_s $rec 1 (local.get $r))))
      (struct.set $rec 1 (local.get $r) (i32.add (struct.get_u $rec 1 (local.get $r)) (i32.const 7)))
      (struct.set $rec 2 (local.get $r) (i32.xor (struct.get_s $rec 2 (local.get $r)) (struct.get $rec 0 (local.get $r))))
      (struct.set $rec 3 (local.get $r) (i64.add (struct.get $rec 3 (local.get $r)) (i64.extend_i32_s (struct.get_s $rec 2 (local.get $r)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 200000)))
    )
    (i32.xor (struct.get $rec 0 (local.get $r)) (i32.wrap_i64 (struct.get $rec 3 (local.get $r))))
  )
)""",
    },
    {
        "feature": "gc",
        "case": "binary-tree-build-sum",
        "name": "WasmGC Binary-Trees Allocation & Traversal",
        "kind": "real-world-kernel",
        "description": "Classic GC binary-trees kernel: recursively builds balanced GC struct trees of depth 13, sums nodes, and releases across 4 iterations.",
        "validate_features": "gc",
        "spec_ops": ["struct.new", "struct.get", "ref.is_null", "ref.as_non_null"],
        "wat": r"""(module
  (type $node (struct (field i32) (field (ref null $node)) (field (ref null $node))))

  (func $make (param $depth i32) (param $val i32) (result (ref $node))
    (if (i32.eqz (local.get $depth))
      (then (return (struct.new $node (local.get $val) (ref.null $node) (ref.null $node)))))
    (struct.new $node
      (local.get $val)
      (call $make (i32.sub (local.get $depth) (i32.const 1)) (i32.sub (i32.shl (local.get $val) (i32.const 1)) (i32.const 1)))
      (call $make (i32.sub (local.get $depth) (i32.const 1)) (i32.shl (local.get $val) (i32.const 1))))
  )

  (func $check (param $n (ref null $node)) (result i32)
    (local $r (ref $node))
    (if (ref.is_null (local.get $n)) (then (return (i32.const 0))))
    (local.set $r (ref.as_non_null (local.get $n)))
    (i32.add
      (struct.get $node 0 (local.get $r))
      (i32.sub (call $check (struct.get $node 1 (local.get $r))) (call $check (struct.get $node 2 (local.get $r)))))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $sum i32)
    (loop $L
      (local.set $sum (i32.add (local.get $sum) (call $check (call $make (i32.const 12) (i32.add (local.get $i) (i32.const 1))))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 4)))
    )
    (local.get $sum)
  )
)""",
    },
    {
        "feature": "gc",
        "case": "linked-list-reverse-map",
        "name": "WasmGC Linked List Build, Reverse & Fold",
        "kind": "real-world-kernel",
        "description": "Builds a 20,000-node GC struct linked list, reverses it in-place with struct.set write barriers, and folds the values.",
        "validate_features": "gc",
        "spec_ops": ["struct.new", "struct.get", "struct.set", "br_on_null"],
        "wat": r"""(module
  (type $cons (struct (field (mut i32)) (field (mut (ref null $cons)))))
  (func (export "run") (result i32)
    (local $i i32) (local $head (ref null $cons)) (local $prev (ref null $cons))
    (local $cur (ref null $cons)) (local $next (ref null $cons)) (local $node (ref $cons)) (local $acc i32)
    ;; Build 20000-node list
    (loop $build
      (local.set $head (struct.new $cons (i32.mul (local.get $i) (i32.const 17)) (local.get $head)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $build (i32.lt_u (local.get $i) (i32.const 20000)))
    )
    ;; In-place reverse 3 times (stresses GC write barriers)
    (local.set $i (i32.const 0))
    (loop $rev_outer
      (local.set $prev (ref.null $cons))
      (local.set $cur (local.get $head))
      (block $done_rev
        (loop $rev
          (local.set $node (br_on_null $done_rev (local.get $cur)))
          (local.set $next (struct.get $cons 1 (local.get $node)))
          (struct.set $cons 1 (local.get $node) (local.get $prev))
          (struct.set $cons 0 (local.get $node) (i32.xor (struct.get $cons 0 (local.get $node)) (local.get $i)))
          (local.set $prev (local.get $node))
          (local.set $cur (local.get $next))
          (br $rev)
        )
      )
      (local.set $head (local.get $prev))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $rev_outer (i32.lt_u (local.get $i) (i32.const 3)))
    )
    ;; Fold
    (local.set $cur (local.get $head))
    (block $done_fold
      (loop $fold
        (local.set $node (br_on_null $done_fold (local.get $cur)))
        (local.set $acc (i32.xor (i32.rotl (local.get $acc) (i32.const 3)) (struct.get $cons 0 (local.get $node))))
        (local.set $cur (struct.get $cons 1 (local.get $node)))
        (br $fold)
      )
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "gc",
        "case": "array-i32-shellsort",
        "name": "WasmGC i32 Array Shellsort",
        "kind": "real-world-kernel",
        "description": "Allocates a 4096-element GC (array (mut i32)) via array.new_default and sorts it in-place with Shellsort using array.get/array.set/array.len.",
        "validate_features": "gc",
        "spec_ops": ["array.new_default", "array.get", "array.set", "array.len"],
        "wat": r"""(module
  (type $arr (array (mut i32)))
  (func (export "run") (result i32)
    (local $a (ref $arr)) (local $n i32) (local $i i32) (local $j i32) (local $gap i32) (local $tmp i32) (local $x i32) (local $chk i32)
    (local.set $n (i32.const 4096))
    (local.set $a (array.new_default $arr (local.get $n)))
    (local.set $x (i32.const 0x12345678))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (array.set $arr (local.get $a) (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $init (i32.lt_u (local.get $i) (array.len (local.get $a))))
    )
    ;; Shellsort
    (local.set $gap (i32.shr_u (local.get $n) (i32.const 1)))
    (loop $gaps
      (if (i32.gt_u (local.get $gap) (i32.const 0))
        (then
          (local.set $i (local.get $gap))
          (loop $outer
            (local.set $tmp (array.get $arr (local.get $a) (local.get $i)))
            (local.set $j (local.get $i))
            (block $done_shift
              (loop $shift
                (br_if $done_shift (i32.lt_u (local.get $j) (local.get $gap)))
                (br_if $done_shift (i32.le_s (array.get $arr (local.get $a) (i32.sub (local.get $j) (local.get $gap))) (local.get $tmp)))
                (array.set $arr (local.get $a) (local.get $j) (array.get $arr (local.get $a) (i32.sub (local.get $j) (local.get $gap))))
                (local.set $j (i32.sub (local.get $j) (local.get $gap)))
                (br $shift)
              )
            )
            (array.set $arr (local.get $a) (local.get $j) (local.get $tmp))
            (local.set $i (i32.add (local.get $i) (i32.const 1)))
            (br_if $outer (i32.lt_u (local.get $i) (local.get $n)))
          )
          (local.set $gap (i32.shr_u (local.get $gap) (i32.const 1)))
          (br $gaps)))
    )
    ;; Checksum sorted array
    (local.set $i (i32.const 0))
    (loop $sum
      (local.set $chk (i32.xor (i32.rotl (local.get $chk) (i32.const 1)) (array.get $arr (local.get $a) (local.get $i))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $sum (i32.lt_u (local.get $i) (local.get $n)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "gc",
        "case": "array-bulk-copy-fill",
        "name": "WasmGC array.fill & array.copy Bulk Ops",
        "kind": "instruction-stress",
        "description": "Stresses GC array.fill, array.copy, and array.get_u on 16 KiB GC byte arrays.",
        "validate_features": "gc",
        "spec_ops": ["array.new", "array.fill", "array.copy", "array.get_u"],
        "wat": r"""(module
  (type $bytes (array (mut i8)))
  (func (export "run") (result i32)
    (local $a (ref $bytes)) (local $b (ref $bytes)) (local $i i32) (local $chk i32)
    (local.set $a (array.new $bytes (i32.const 0x33) (i32.const 16384)))
    (local.set $b (array.new $bytes (i32.const 0x77) (i32.const 16384)))
    (loop $L
      (array.fill $bytes (local.get $a) (i32.and (i32.mul (local.get $i) (i32.const 31)) (i32.const 4095)) (local.get $i) (i32.const 4096))
      (array.copy $bytes $bytes (local.get $b) (i32.const 0) (local.get $a) (i32.const 0) (i32.const 16384))
      (array.copy $bytes $bytes (local.get $a) (i32.const 16) (local.get $b) (i32.const 0) (i32.const 16368))
      (local.set $chk (i32.xor (i32.rotl (local.get $chk) (i32.const 3))
        (array.get_u $bytes (local.get $a) (i32.and (i32.mul (local.get $i) (i32.const 97)) (i32.const 16383)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 250)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "gc",
        "case": "subtyping-ast-eval",
        "name": "WasmGC Polymorphic AST Evaluator (br_on_cast)",
        "kind": "real-world-kernel",
        "description": "Evaluates a GC expression tree with subtyping hierarchy ($expr -> $lit, $add, $mul) dispatched via br_on_cast.",
        "validate_features": "gc",
        "spec_ops": ["sub", "sub final", "br_on_cast", "struct.get"],
        "wat": r"""(module
  (rec
    (type $expr (sub (struct)))
    (type $lit (sub final $expr (struct (field i32))))
    (type $add (sub final $expr (struct (field (ref $expr)) (field (ref $expr)))))
    (type $mul (sub final $expr (struct (field (ref $expr)) (field (ref $expr)))))
  )

  (func $build (param $d i32) (param $seed i32) (result (ref $expr))
    (if (i32.eqz (local.get $d))
      (then (return (struct.new $lit (i32.or (i32.and (local.get $seed) (i32.const 15)) (i32.const 1))))))
    (if (i32.and (local.get $d) (i32.const 1))
      (then
        (return (struct.new $add
          (call $build (i32.sub (local.get $d) (i32.const 1)) (i32.add (local.get $seed) (i32.const 3)))
          (call $build (i32.sub (local.get $d) (i32.const 1)) (i32.add (local.get $seed) (i32.const 7)))))))
    (struct.new $mul
      (call $build (i32.sub (local.get $d) (i32.const 1)) (i32.add (local.get $seed) (i32.const 5)))
      (call $build (i32.sub (local.get $d) (i32.const 1)) (i32.add (local.get $seed) (i32.const 11))))
  )

  (func $eval (param $e (ref $expr)) (result i32)
    (local $l (ref $lit)) (local $a (ref $add)) (local $m (ref $mul))
    (block $is_lit (result (ref $lit))
      (block $is_add (result (ref $add))
        (block $is_mul (result (ref $mul))
          (drop (br_on_cast $is_lit (ref $expr) (ref $lit)
            (br_on_cast $is_add (ref $expr) (ref $add)
              (br_on_cast $is_mul (ref $expr) (ref $mul) (local.get $e)))))
          (return (i32.const 0))
        )
        (local.set $m)
        (return (i32.mul (call $eval (struct.get $mul 0 (local.get $m))) (call $eval (struct.get $mul 1 (local.get $m)))))
      )
      (local.set $a)
      (return (i32.add (call $eval (struct.get $add 0 (local.get $a))) (call $eval (struct.get $add 1 (local.get $a)))))
    )
    (local.set $l)
    (struct.get $lit 0 (local.get $l))
  )

  (func (export "run") (result i32)
    (local $tree (ref $expr)) (local $i i32) (local $acc i32)
    (local.set $tree (call $build (i32.const 11) (i32.const 1)))
    (loop $L
      (local.set $acc (i32.add (i32.rotl (local.get $acc) (i32.const 1)) (call $eval (local.get $tree))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 48)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "gc",
        "case": "i31-tagged-values",
        "name": "WasmGC i31ref Tagged Dynamic-Value Dispatch",
        "kind": "real-world-kernel",
        "description": "Dynamic-language tagged value array mixing unboxed i31ref integers and boxed f64 GC structs, dispatched with br_on_cast.",
        "validate_features": "gc",
        "spec_ops": ["ref.i31", "i31.get_s", "br_on_cast (ref any) (ref i31)", "ref.cast"],
        "wat": r"""(module
  (type $box (struct (field i32)))
  (type $vec (array (mut anyref)))
  (func (export "run") (result i32)
    (local $v (ref $vec)) (local $i i32) (local $pass i32) (local $acc i32) (local $item anyref)
    (local.set $v (array.new_default $vec (i32.const 2048)))
    (loop $init
      (if (i32.and (local.get $i) (i32.const 3))
        (then (array.set $vec (local.get $v) (local.get $i) (ref.i31 (i32.sub (local.get $i) (i32.const 1000)))))
        (else (array.set $vec (local.get $v) (local.get $i) (struct.new $box (i32.mul (local.get $i) (i32.const 7))))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 2048)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $item (array.get $vec (local.get $v) (local.get $i)))
        (block $next
          (block $is_i31 (result (ref i31))
            (drop (br_on_cast $is_i31 anyref (ref i31) (local.get $item)))
            (local.set $acc (i32.add (local.get $acc) (struct.get $box 0 (ref.cast (ref $box) (local.get $item)))))
            (br $next)
          )
          (local.set $acc (i32.xor (i31.get_s) (local.get $acc)))
        )
        (local.set $i (i32.add (local.get $i) (i32.const 1)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 2048)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 120)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "gc",
        "case": "closure-env-dispatch",
        "name": "WasmGC Closure Struct + call_ref Dispatch",
        "kind": "real-world-kernel",
        "description": "Functional closure objects pairing a GC environment struct with a typed (ref $fn) invoked via call_ref in a hot map-reduce loop.",
        "validate_features": "gc,function-references",
        "spec_ops": ["struct.new", "struct.get", "call_ref"],
        "wat": r"""(module
  (rec
    (type $closure (struct (field (ref $fn)) (field i32) (field i32)))
    (type $fn (func (param (ref $closure) i32) (result i32)))
  )
  (elem declare func $affine $xor_mul)
  (func $affine (type $fn) (param $env (ref $closure)) (param $x i32) (result i32)
    (i32.add (i32.mul (local.get $x) (struct.get $closure 1 (local.get $env))) (struct.get $closure 2 (local.get $env)))
  )
  (func $xor_mul (type $fn) (param $env (ref $closure)) (param $x i32) (result i32)
    (i32.mul (i32.xor (local.get $x) (struct.get $closure 1 (local.get $env))) (struct.get $closure 2 (local.get $env)))
  )

  (func (export "run") (result i32)
    (local $c0 (ref $closure)) (local $c1 (ref $closure)) (local $cur (ref $closure)) (local $i i32) (local $acc i32)
    (local.set $c0 (struct.new $closure (ref.func $affine) (i32.const 3) (i32.const 11)))
    (local.set $c1 (struct.new $closure (ref.func $xor_mul) (i32.const 0x5a5a) (i32.const 7)))
    (local.set $acc (i32.const 1))
    (loop $L
      (local.set $cur (select (result (ref $closure)) (local.get $c0) (local.get $c1) (i32.and (local.get $i) (i32.const 1))))
      (local.set $acc (call_ref $fn (local.get $cur) (local.get $acc) (struct.get $closure 0 (local.get $cur))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 100000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "gc",
        "case": "gc-graph-bfs",
        "name": "WasmGC Adjacency-List Graph BFS",
        "kind": "real-world-kernel",
        "description": "Builds a 512-node directed graph using GC structs and reference arrays, then runs repeated breadth-first traversals.",
        "validate_features": "gc",
        "spec_ops": ["array.new_default", "struct.new", "array.get", "array.set", "struct.get", "struct.set"],
        "wat": r"""(module
  (rec
    (type $edge_arr (array (mut i32)))
    (type $node (struct (field i32) (field (mut i32)) (field (ref $edge_arr))))
    (type $graph (array (mut (ref null $node))))
  )
  (type $q_arr (array (mut i32)))

  (func (export "run") (result i32)
    (local $n i32) (local $g (ref $graph)) (local $q (ref $q_arr))
    (local $i i32) (local $j i32) (local $e (ref $edge_arr)) (local $head i32) (local $tail i32)
    (local $u i32) (local $v i32) (local $nu (ref $node)) (local $nv (ref $node))
    (local $pass i32) (local $chk i32)
    (local.set $n (i32.const 512))
    (local.set $g (array.new_default $graph (local.get $n)))
    (local.set $q (array.new_default $q_arr (local.get $n)))
    ;; Build deterministic 4-out-degree graph
    (loop $build
      (local.set $e (array.new_default $edge_arr (i32.const 4)))
      (array.set $edge_arr (local.get $e) (i32.const 0) (i32.and (i32.add (i32.mul (local.get $i) (i32.const 3)) (i32.const 1)) (i32.const 511)))
      (array.set $edge_arr (local.get $e) (i32.const 1) (i32.and (i32.add (i32.mul (local.get $i) (i32.const 5)) (i32.const 7)) (i32.const 511)))
      (array.set $edge_arr (local.get $e) (i32.const 2) (i32.and (i32.add (i32.mul (local.get $i) (i32.const 7)) (i32.const 13)) (i32.const 511)))
      (array.set $edge_arr (local.get $e) (i32.const 3) (i32.and (i32.add (local.get $i) (i32.const 1)) (i32.const 511)))
      (array.set $graph (local.get $g) (local.get $i) (struct.new $node (local.get $i) (i32.const 0) (local.get $e)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $build (i32.lt_u (local.get $i) (local.get $n)))
    )
    ;; Run 32 BFS passes from different roots
    (local.set $pass (i32.const 1))
    (loop $bfs_outer
      (local.set $head (i32.const 0))
      (local.set $tail (i32.const 1))
      (local.set $u (i32.and (i32.mul (local.get $pass) (i32.const 17)) (i32.const 511)))
      (array.set $q_arr (local.get $q) (i32.const 0) (local.get $u))
      (struct.set $node 1 (ref.as_non_null (array.get $graph (local.get $g) (local.get $u))) (local.get $pass))
      (loop $bfs
        (local.set $u (array.get $q_arr (local.get $q) (local.get $head)))
        (local.set $head (i32.add (local.get $head) (i32.const 1)))
        (local.set $nu (ref.as_non_null (array.get $graph (local.get $g) (local.get $u))))
        (local.set $e (struct.get $node 2 (local.get $nu)))
        (local.set $j (i32.const 0))
        (loop $adj
          (local.set $v (array.get $edge_arr (local.get $e) (local.get $j)))
          (local.set $nv (ref.as_non_null (array.get $graph (local.get $g) (local.get $v))))
          (if (i32.ne (struct.get $node 1 (local.get $nv)) (local.get $pass))
            (then
              (struct.set $node 1 (local.get $nv) (local.get $pass))
              (array.set $q_arr (local.get $q) (local.get $tail) (local.get $v))
              (local.set $tail (i32.add (local.get $tail) (i32.const 1)))
              (local.set $chk (i32.xor (i32.rotl (local.get $chk) (i32.const 1)) (struct.get $node 0 (local.get $nv))))))
          (local.set $j (i32.add (local.get $j) (i32.const 1)))
          (br_if $adj (i32.lt_u (local.get $j) (i32.const 4)))
        )
        (br_if $bfs (i32.lt_u (local.get $head) (local.get $tail)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $bfs_outer (i32.le_u (local.get $pass) (i32.const 32)))
    )
    (local.get $chk)
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 13. typed-function-references (5 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "typed-function-references",
        "case": "call-ref-direct-loop",
        "name": "Monomorphic call_ref Hot Loop",
        "kind": "instruction-stress",
        "description": "Tight loop invoking a non-nullable typed (ref $fn) via call_ref to measure typed indirect call overhead.",
        "validate_features": "function-references",
        "spec_ops": ["call_ref", "ref.func"],
        "wat": r"""(module
  (type $fn (func (param i32 i32) (result i32)))
  (elem declare func $mix)
  (func $mix (type $fn) (param $a i32) (param $b i32) (result i32)
    (i32.xor (i32.rotl (i32.add (local.get $a) (local.get $b)) (i32.const 5)) (i32.const 0x9e3779b9))
  )
  (func (export "run") (result i32)
    (local $f (ref $fn)) (local $i i32) (local $acc i32)
    (local.set $f (ref.func $mix))
    (local.set $acc (i32.const 0x12345678))
    (loop $L
      (local.set $acc (call_ref $fn (local.get $acc) (local.get $i) (local.get $f)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 180000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "typed-function-references",
        "case": "call-ref-polymorphic-map",
        "name": "Higher-Order Array Map-Reduce via call_ref",
        "kind": "real-world-kernel",
        "description": "Generic map-reduce function over a 4096-element i32 buffer parameterized by a typed (ref $op) callback.",
        "validate_features": "function-references",
        "spec_ops": ["(param (ref $op))", "call_ref"],
        "wat": r"""(module
  (memory 1)
  (type $op (func (param i32) (result i32)))
  (elem declare func $hash1 $hash2 $hash3)
  (func $hash1 (type $op) (i32.mul (i32.xor (local.get 0) (i32.const 0x27d4eb2d)) (i32.const 1664525)))
  (func $hash2 (type $op) (i32.xor (local.get 0) (i32.shr_u (local.get 0) (i32.const 15))))
  (func $hash3 (type $op) (i32.add (i32.rotl (local.get 0) (i32.const 7)) (i32.const 1013904223)))

  (func $map_reduce (param $len i32) (param $f (ref $op)) (result i32)
    (local $i i32) (local $v i32) (local $acc i32)
    (loop $L
      (local.set $v (call_ref $op (i32.load (local.get $i)) (local.get $f)))
      (i32.store (local.get $i) (local.get $v))
      (local.set $acc (i32.xor (local.get $acc) (local.get $v)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $L (i32.lt_u (local.get $i) (local.get $len)))
    )
    (local.get $acc)
  )

  (func (export "run") (result i32)
    (local $i i32) (local $chk i32)
    (loop $init
      (i32.store (local.get $i) (i32.add (local.get $i) (i32.const 1)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 16384)))
    )
    (local.set $i (i32.const 0))
    (loop $passes
      (local.set $chk (i32.xor (local.get $chk) (call $map_reduce (i32.const 16384) (ref.func $hash1))))
      (local.set $chk (i32.xor (local.get $chk) (call $map_reduce (i32.const 16384) (ref.func $hash2))))
      (local.set $chk (i32.xor (local.get $chk) (call $map_reduce (i32.const 16384) (ref.func $hash3))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $passes (i32.lt_u (local.get $i) (i32.const 48)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "typed-function-references",
        "case": "return-call-ref-fsm",
        "name": "Typed return_call_ref State Machine",
        "kind": "real-world-kernel",
        "description": "Tail-recursive 3-state machine transitioning via return_call_ref with typed non-nullable (ref $state) references.",
        "validate_features": "function-references,tail-call",
        "spec_ops": ["return_call_ref", "(ref $state)"],
        "wat": r"""(module
  (type $state (func (param i32 i32) (result i32)))
  (elem declare func $st0 $st1 $st2)
  (func $st0 (type $state) (param $n i32) (param $acc i32) (result i32)
    (if (i32.eqz (local.get $n)) (then (return (local.get $acc))))
    (return_call_ref $state (i32.sub (local.get $n) (i32.const 1)) (i32.add (local.get $acc) (local.get $n))
      (select (result (ref $state)) (ref.func $st1) (ref.func $st2) (i32.and (local.get $acc) (i32.const 1))))
  )
  (func $st1 (type $state) (param $n i32) (param $acc i32) (result i32)
    (if (i32.eqz (local.get $n)) (then (return (local.get $acc))))
    (return_call_ref $state (i32.sub (local.get $n) (i32.const 1)) (i32.xor (i32.rotl (local.get $acc) (i32.const 3)) (i32.const 0x55))
      (ref.func $st2))
  )
  (func $st2 (type $state) (param $n i32) (param $acc i32) (result i32)
    (if (i32.eqz (local.get $n)) (then (return (local.get $acc))))
    (return_call_ref $state (i32.sub (local.get $n) (i32.const 1)) (i32.mul (local.get $acc) (i32.const 31))
      (ref.func $st0))
  )
  (func (export "run") (result i32)
    (call $st0 (i32.const 400000) (i32.const 7))
  )
)""",
    },
    {
        "feature": "typed-function-references",
        "case": "br-on-null-option-chain",
        "name": "Nullable Typed Table Dispatch (br_on_null / br_on_non_null)",
        "kind": "instruction-stress",
        "description": "Dispatches over a sparse nullable (ref null $fn) table using br_on_null and br_on_non_null without runtime type checks.",
        "validate_features": "function-references",
        "spec_ops": ["br_on_null", "br_on_non_null", "call_ref"],
        "wat": r"""(module
  (type $fn (func (param i32) (result i32)))
  (table $t 8 (ref null $fn))
  (elem (i32.const 0) (ref null $fn) (ref.func $f0) (ref.null $fn) (ref.func $f1) (ref.null $fn) (ref.func $f2) (ref.func $f0) (ref.null $fn) (ref.func $f1))
  (func $f0 (type $fn) (i32.add (local.get 0) (i32.const 11)))
  (func $f1 (type $fn) (i32.xor (local.get 0) (i32.const 0x3333)))
  (func $f2 (type $fn) (i32.rotl (local.get 0) (i32.const 5)))

  (func (export "run") (result i32)
    (local $i i32) (local $acc i32) (local $f (ref $fn))
    (local.set $acc (i32.const 99))
    (loop $L
      (block $was_null
        (local.set $f (br_on_null $was_null (table.get $t (i32.and (local.get $i) (i32.const 7)))))
        (local.set $acc (call_ref $fn (local.get $acc) (local.get $f)))
      )
      (local.set $acc (i32.add (local.get $acc) (i32.const 1)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 150000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "typed-function-references",
        "case": "non-null-table-pipeline",
        "name": "Non-Nullable Typed Function Table Pipeline",
        "kind": "real-world-kernel",
        "description": "4-stage transform pipeline stored in a non-nullable (table 4 (ref $stage) (ref.func $s0)) table, eliminating null checks.",
        "validate_features": "function-references",
        "spec_ops": ["table (ref $stage) init", "table.get", "call_ref"],
        "wat": r"""(module
  (type $stage (func (param i32) (result i32)))
  (table $pipe 4 (ref $stage) (ref.func $s0))
  (elem (i32.const 0) (ref $stage) (ref.func $s0) (ref.func $s1) (ref.func $s2) (ref.func $s3))
  (func $s0 (type $stage) (i32.add (local.get 0) (i32.const 17)))
  (func $s1 (type $stage) (i32.mul (local.get 0) (i32.const 2654435761)))
  (func $s2 (type $stage) (i32.xor (local.get 0) (i32.shr_u (local.get 0) (i32.const 13))))
  (func $s3 (type $stage) (i32.rotl (local.get 0) (i32.const 7)))

  (func (export "run") (result i32)
    (local $i i32) (local $v i32)
    (local.set $v (i32.const 123456))
    (loop $L
      (local.set $v (call_ref $stage (local.get $v) (table.get $pipe (i32.const 0))))
      (local.set $v (call_ref $stage (local.get $v) (table.get $pipe (i32.const 1))))
      (local.set $v (call_ref $stage (local.get $v) (table.get $pipe (i32.const 2))))
      (local.set $v (call_ref $stage (local.get $v) (table.get $pipe (i32.const 3))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 50000)))
    )
    (local.get $v)
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 14. memory64 (6 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "memory64",
        "case": "mem64-sequential-sum",
        "name": "Memory64 Sequential 64-bit Indexed Load/Sum",
        "kind": "instruction-stress",
        "description": "Sequential i64-indexed i64.load checksum over a 256 KiB memory64 buffer x 16 passes, measuring 64-bit bounds-check overhead.",
        "validate_features": "memory64",
        "spec_ops": ["memory i64", "i64.load (i64 addr)", "i64.store (i64 addr)"],
        "wat": r"""(module
  (memory i64 4)
  (func (export "run") (result i32)
    (local $p i64) (local $pass i32) (local $acc i64)
    (loop $init
      (i64.store (local.get $p) (i64.mul (i64.add (local.get $p) (i64.const 1)) (i64.const 6364136223846793005)))
      (local.set $p (i64.add (local.get $p) (i64.const 8)))
      (br_if $init (i64.lt_u (local.get $p) (i64.const 262144)))
    )
    (loop $outer
      (local.set $p (i64.const 0))
      (loop $inner
        (local.set $acc (i64.xor (i64.rotl (local.get $acc) (i64.const 1)) (i64.load (local.get $p))))
        (local.set $p (i64.add (local.get $p) (i64.const 8)))
        (br_if $inner (i64.lt_u (local.get $p) (i64.const 262144)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 17)))
    )
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)""",
    },
    {
        "feature": "memory64",
        "case": "mem64-random-gather",
        "name": "Memory64 Random-Access Bounds-Check Stress",
        "kind": "instruction-stress",
        "description": "PRNG-indexed random loads and stores across a 256 KiB memory64 buffer preventing static bounds-check elimination.",
        "validate_features": "memory64",
        "spec_ops": ["memory i64", "i32.load (i64 addr)", "i32.store (i64 addr)"],
        "wat": r"""(module
  (memory i64 4)
  (func (export "run") (result i32)
    (local $p i64) (local $i i32) (local $x i64) (local $idx i64) (local $acc i32)
    (loop $init
      (i32.store (local.get $p) (i32.wrap_i64 (i64.mul (local.get $p) (i64.const 2654435761))))
      (local.set $p (i64.add (local.get $p) (i64.const 4)))
      (br_if $init (i64.lt_u (local.get $p) (i64.const 262144)))
    )
    (local.set $x (i64.const 0x9e3779b97f4a7c15))
    (loop $L
      (local.set $x (i64.add (i64.mul (local.get $x) (i64.const 6364136223846793005)) (i64.const 1442695040888963407)))
      (local.set $idx (i64.and (i64.shr_u (local.get $x) (i64.const 32)) (i64.const 262140)))
      (local.set $acc (i32.xor (local.get $acc) (i32.load (local.get $idx))))
      (i32.store (local.get $idx) (i32.add (local.get $acc) (local.get $i)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 180000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "memory64",
        "case": "mem64-bulk-copy-fill",
        "name": "Memory64 Bulk memory.fill & memory.copy",
        "kind": "instruction-stress",
        "description": "64-bit addressed memory.fill and memory.copy over 64 KiB regions in memory64.",
        "validate_features": "memory64,bulk-memory",
        "spec_ops": ["memory i64", "memory.fill (i64)", "memory.copy (i64)"],
        "wat": r"""(module
  (memory i64 4)
  (func (export "run") (result i32)
    (local $i i32) (local $chk i32)
    (loop $L
      (memory.fill (i64.const 0) (i32.xor (local.get $i) (i32.const 0x5a)) (i64.const 65536))
      (memory.copy (i64.const 65536) (i64.const 0) (i64.const 65536))
      (local.set $chk (i32.add (i32.rotl (local.get $chk) (i32.const 1))
        (i32.load (i64.add (i64.const 65536) (i64.extend_i32_u (i32.and (i32.mul (local.get $i) (i32.const 1021)) (i32.const 65532)))))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 120)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "memory64",
        "case": "mem64-shellsort",
        "name": "Memory64 In-Place i32 Array Shellsort",
        "kind": "real-world-kernel",
        "description": "In-place Shellsort over 8192 i32 keys stored in a 64-bit linear memory.",
        "validate_features": "memory64",
        "spec_ops": ["memory i64", "i32.load (i64)", "i32.store (i64)"],
        "wat": r"""(module
  (memory i64 1)
  (func (export "run") (result i32)
    (local $n i64) (local $i i64) (local $j i64) (local $gap i64) (local $tmp i32) (local $x i32) (local $chk i32)
    (local.set $n (i64.const 8192))
    (local.set $x (i32.const 0x31415926))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store (i64.shl (local.get $i) (i64.const 2)) (local.get $x))
      (local.set $i (i64.add (local.get $i) (i64.const 1)))
      (br_if $init (i64.lt_u (local.get $i) (local.get $n)))
    )
    (local.set $gap (i64.shr_u (local.get $n) (i64.const 1)))
    (loop $gaps
      (if (i64.gt_u (local.get $gap) (i64.const 0))
        (then
          (local.set $i (local.get $gap))
          (loop $outer
            (local.set $tmp (i32.load (i64.shl (local.get $i) (i64.const 2))))
            (local.set $j (local.get $i))
            (block $done_shift
              (loop $shift
                (br_if $done_shift (i64.lt_u (local.get $j) (local.get $gap)))
                (br_if $done_shift (i32.le_s (i32.load (i64.shl (i64.sub (local.get $j) (local.get $gap)) (i64.const 2))) (local.get $tmp)))
                (i32.store (i64.shl (local.get $j) (i64.const 2)) (i32.load (i64.shl (i64.sub (local.get $j) (local.get $gap)) (i64.const 2))))
                (local.set $j (i64.sub (local.get $j) (local.get $gap)))
                (br $shift)
              )
            )
            (i32.store (i64.shl (local.get $j) (i64.const 2)) (local.get $tmp))
            (local.set $i (i64.add (local.get $i) (i64.const 1)))
            (br_if $outer (i64.lt_u (local.get $i) (local.get $n)))
          )
          (local.set $gap (i64.shr_u (local.get $gap) (i64.const 1)))
          (br $gaps)))
    )
    (local.set $i (i64.const 0))
    (loop $sum
      (local.set $chk (i32.xor (i32.rotl (local.get $chk) (i32.const 1)) (i32.load (i64.shl (local.get $i) (i64.const 2)))))
      (local.set $i (i64.add (local.get $i) (i64.const 1)))
      (br_if $sum (i64.lt_u (local.get $i) (local.get $n)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "memory64",
        "case": "mem64-hash-table",
        "name": "Memory64 Open-Addressing Hash Table",
        "kind": "real-world-kernel",
        "description": "Linear-probing open-addressing hash table in memory64 inserting 4096 keys and executing 40k lookups.",
        "validate_features": "memory64,bulk-memory",
        "spec_ops": ["memory i64", "memory.fill (i64)", "i32.load (i64)", "i32.store (i64)"],
        "wat": r"""(module
  (memory i64 2)
  ;; 8192 slots x 8 bytes (key: i32, val: i32) = 65536 bytes
  (func (export "run") (result i32)
    (local $i i32) (local $k i32) (local $slot i64) (local $cur i32) (local $acc i32)
    (memory.fill (i64.const 0) (i32.const 0) (i64.const 65536))
    ;; Insert 4096 non-zero keys
    (local.set $i (i32.const 1))
    (loop $ins
      (local.set $k (i32.or (i32.mul (local.get $i) (i32.const 2654435761)) (i32.const 1)))
      (local.set $slot (i64.extend_i32_u (i32.and (i32.shr_u (local.get $k) (i32.const 19)) (i32.const 8191))))
      (loop $probe_ins
        (if (i32.eqz (i32.load (i64.shl (local.get $slot) (i64.const 3))))
          (then
            (i32.store (i64.shl (local.get $slot) (i64.const 3)) (local.get $k))
            (i32.store (i64.add (i64.shl (local.get $slot) (i64.const 3)) (i64.const 4)) (i32.mul (local.get $i) (i32.const 7))))
          (else
            (local.set $slot (i64.and (i64.add (local.get $slot) (i64.const 1)) (i64.const 8191)))
            (br $probe_ins)))
      )
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $ins (i32.le_u (local.get $i) (i32.const 4096)))
    )
    ;; 40k lookups
    (local.set $i (i32.const 1))
    (loop $lkp
      (local.set $k (i32.or (i32.mul (i32.add (i32.and (local.get $i) (i32.const 4095)) (i32.const 1)) (i32.const 2654435761)) (i32.const 1)))
      (local.set $slot (i64.extend_i32_u (i32.and (i32.shr_u (local.get $k) (i32.const 19)) (i32.const 8191))))
      (block $found
        (loop $probe_lkp
          (local.set $cur (i32.load (i64.shl (local.get $slot) (i64.const 3))))
          (br_if $found (i32.eqz (local.get $cur)))
          (if (i32.eq (local.get $cur) (local.get $k))
            (then
              (local.set $acc (i32.xor (local.get $acc) (i32.load (i64.add (i64.shl (local.get $slot) (i64.const 3)) (i64.const 4)))))
              (br $found)))
          (local.set $slot (i64.and (i64.add (local.get $slot) (i64.const 1)) (i64.const 8191)))
          (br $probe_lkp)
        )
      )
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $lkp (i32.le_u (local.get $i) (i32.const 120000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "memory64",
        "case": "table64-indirect-dispatch",
        "name": "Table64 64-bit Indexed call_indirect",
        "kind": "instruction-stress",
        "description": "Dispatches 150k indirect calls through a 64-bit indexed table (table i64 8 funcref).",
        "validate_features": "memory64",
        "spec_ops": ["table i64", "call_indirect (i64 index)"],
        "wat": r"""(module
  (type $fn (func (param i32) (result i32)))
  (table $t64 i64 8 funcref)
  (elem (table $t64) (i64.const 0) func $f0 $f1 $f2 $f3 $f0 $f1 $f2 $f3)
  (func $f0 (type $fn) (i32.add (local.get 0) (i32.const 7)))
  (func $f1 (type $fn) (i32.xor (local.get 0) (i32.const 0x55aa)))
  (func $f2 (type $fn) (i32.rotl (local.get 0) (i32.const 3)))
  (func $f3 (type $fn) (i32.mul (local.get 0) (i32.const 5)))

  (func (export "run") (result i32)
    (local $i i64) (local $acc i32)
    (local.set $acc (i32.const 42))
    (loop $L
      (local.set $acc (call_indirect $t64 (type $fn) (local.get $acc) (i64.and (local.get $i) (i64.const 7))))
      (local.set $i (i64.add (local.get $i) (i64.const 1)))
      (br_if $L (i64.lt_u (local.get $i) (i64.const 150000)))
    )
    (local.get $acc)
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 15. exceptions (5 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "exceptions",
        "case": "try-table-zero-cost-happy",
        "name": "Zero-Cost try_table Happy-Path Overhead",
        "kind": "instruction-stress",
        "description": "Enters and exits a try_table block 200k times without throwing, measuring zero-cost exception-handling happy-path overhead.",
        "validate_features": "exceptions",
        "spec_ops": ["tag", "try_table", "catch"],
        "wat": r"""(module
  (tag $err (param i32))
  (func $work (param $x i32) (result i32)
    (if (i32.eq (local.get $x) (i32.const -1))
      (then (throw $err (local.get $x))))
    (i32.xor (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223))
  )
  (func (export "run") (result i32)
    (local $i i32) (local $acc i32)
    (local.set $acc (i32.const 1))
    (loop $L
      (local.set $acc
        (block $caught (result i32)
          (try_table (result i32) (catch $err $caught)
            (call $work (i32.add (local.get $acc) (local.get $i)))
          )
        ))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 200000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "exceptions",
        "case": "throw-catch-shallow",
        "name": "Shallow throw / catch Latency",
        "kind": "instruction-stress",
        "description": "Throws and immediately catches a tagged i32 exception 10,000 times to measure exception creation and shallow catch latency.",
        "validate_features": "exceptions",
        "spec_ops": ["tag", "throw", "try_table", "catch"],
        "wat": r"""(module
  (tag $e (param i32))
  (func $boom (param $v i32) (result i32)
    (throw $e (i32.xor (local.get $v) (i32.const 0x5a5a)))
  )
  (func (export "run") (result i32)
    (local $i i32) (local $acc i32)
    (loop $L
      (local.set $acc (i32.add (local.get $acc)
        (block $c (result i32)
          (try_table (result i32) (catch $e $c)
            (call $boom (local.get $i))
          )
        )))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 10000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "exceptions",
        "case": "throw-catch-deep-unwind",
        "name": "Deep Stack Unwinding (12 Frames)",
        "kind": "real-world-kernel",
        "description": "Throws from 12 recursive frames deep and catches at the root 4,000 times to measure multi-frame stack unwinding cost.",
        "validate_features": "exceptions",
        "spec_ops": ["throw", "try_table", "catch (deep unwind)"],
        "wat": r"""(module
  (tag $abort (param i32))
  (func $recurse (param $depth i32) (param $v i32) (result i32)
    (if (i32.eqz (local.get $depth))
      (then (throw $abort (local.get $v))))
    (i32.add (i32.const 1) (call $recurse (i32.sub (local.get $depth) (i32.const 1)) (i32.xor (i32.mul (local.get $v) (i32.const 3)) (local.get $depth))))
  )
  (func (export "run") (result i32)
    (local $i i32) (local $acc i32)
    (loop $L
      (local.set $acc (i32.xor (local.get $acc)
        (block $c (result i32)
          (try_table (result i32) (catch $abort $c)
            (call $recurse (i32.const 12) (local.get $i))
          )
        )))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 4000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "exceptions",
        "case": "throw-ref-rethrow-chain",
        "name": "exnref Catch-Cleanup-Rethrow Chain",
        "kind": "real-world-kernel",
        "description": "Multi-layer catch_all_ref + cleanup + throw_ref rethrow chain testing first-class exnref propagation.",
        "validate_features": "exceptions",
        "spec_ops": ["catch_all_ref", "exnref", "throw_ref", "catch"],
        "wat": r"""(module
  (tag $fail (param i32))
  (global $cleanups (mut i32) (i32.const 0))

  (func $inner (param $x i32) (result i32)
    (throw $fail (i32.add (local.get $x) (i32.const 7)))
  )
  (func $middle (param $x i32) (result i32)
    (local $ex exnref)
    (block $on_any (result exnref)
      (try_table (result i32) (catch_all_ref $on_any)
        (call $inner (local.get $x))
      )
      (return)
    )
    (local.set $ex)
    (global.set $cleanups (i32.add (global.get $cleanups) (i32.const 1)))
    (throw_ref (local.get $ex))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $acc i32)
    (global.set $cleanups (i32.const 0))
    (loop $L
      (local.set $acc (i32.add (local.get $acc)
        (block $caught (result i32)
          (try_table (result i32) (catch $fail $caught)
            (call $middle (local.get $i))
          )
        )))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 5000)))
    )
    (i32.xor (local.get $acc) (global.get $cleanups))
  )
)""",
    },
    {
        "feature": "exceptions",
        "case": "parser-backtrack-exn",
        "name": "Parser Backtracking with Mixed Happy & Throw Paths",
        "kind": "real-world-kernel",
        "description": "Simulated parser validating 50k records where ~95% succeed on the happy path and ~5% backtrack via tagged exceptions.",
        "validate_features": "exceptions",
        "spec_ops": ["try_table", "catch", "throw", "tag"],
        "wat": r"""(module
  (tag $syntax_err (param i32))
  (func $parse_record (param $v i32) (result i32)
    ;; ~1 in 16 records fails validation and backtracks via exception
    (if (i32.eqz (i32.and (local.get $v) (i32.const 15)))
      (then (throw $syntax_err (i32.and (local.get $v) (i32.const 255)))))
    (i32.add (i32.mul (local.get $v) (i32.const 17)) (i32.const 3))
  )
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $acc i32)
    (local.set $x (i32.const 0x13579bdf))
    (loop $L
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (local.set $acc (i32.xor (local.get $acc)
        (block $recover (result i32)
          (try_table (result i32) (catch $syntax_err $recover)
            (call $parse_record (local.get $x))
          )
        )))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 50000)))
    )
    (local.get $acc)
  )
)""",
    },
]
