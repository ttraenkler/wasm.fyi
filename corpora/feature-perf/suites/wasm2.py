"""
Wasm 2.0 feature performance workloads (7 features, 40 workloads):
  - mutable-globals (4)
  - sign-extension (4)
  - saturating-float-to-int (4)
  - multi-value (5)
  - bulk-memory (6)
  - reference-types (5)
  - simd (12)
"""

WORKLOADS = [
    # ══════════════════════════════════════════════════════════════════════
    # 1. mutable-globals (4 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "mutable-globals",
        "case": "counter-hot-loop",
        "name": "Mutable Global Hot Accumulator",
        "kind": "instruction-stress",
        "description": "Tight loop mutating 4 exported mutable i32/i64 globals across helper calls to stress global.get/global.set codegen and register spilling.",
        "validate_features": "mutable-global",
        "spec_ops": ["export (mut i32)", "export (mut i64)", "global.get", "global.set"],
        "wat": r"""(module
  (global $g0 (export "g0") (mut i32) (i32.const 0))
  (global $g1 (export "g1") (mut i32) (i32.const 0))
  (global $g2 (export "g2") (mut i64) (i64.const 0))
  (global $g3 (export "g3") (mut i64) (i64.const 0))

  (func $step (param $k i32)
    (global.set $g0 (i32.xor (i32.add (global.get $g0) (local.get $k)) (i32.rotl (global.get $g1) (i32.const 5))))
    (global.set $g1 (i32.add (global.get $g1) (i32.mul (global.get $g0) (i32.const 1664525))))
    (global.set $g2 (i64.add (global.get $g2) (i64.extend_i32_u (global.get $g0))))
    (global.set $g3 (i64.xor (global.get $g3) (i64.rotl (global.get $g2) (i64.const 13))))
  )

  (func (export "run") (result i32)
    (local $i i32)
    (global.set $g0 (i32.const 0x12345678))
    (global.set $g1 (i32.const 0x9e3779b9))
    (global.set $g2 (i64.const 0x0123456789abcdef))
    (global.set $g3 (i64.const 0xfedcba9876543210))
    (loop $L
      (call $step (local.get $i))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 200000)))
    )
    (i32.xor
      (i32.xor (global.get $g0) (global.get $g1))
      (i32.xor (i32.wrap_i64 (global.get $g2)) (i32.wrap_i64 (i64.shr_u (global.get $g3) (i64.const 32)))))
  )
)""",
    },
    {
        "feature": "mutable-globals",
        "case": "xorshift-prng-state",
        "name": "Xorshift128+ PRNG in Exported Globals",
        "kind": "real-world-kernel",
        "description": "Xorshift128+ pseudorandom stream whose state lives in exported mutable i64 globals, folding 250k generated words.",
        "validate_features": "mutable-global",
        "spec_ops": ["export (mut i64)", "global.get", "global.set"],
        "wat": r"""(module
  (global $s0 (export "rng_s0") (mut i64) (i64.const 0))
  (global $s1 (export "rng_s1") (mut i64) (i64.const 0))

  (func $next_u64 (result i64)
    (local $x i64) (local $y i64)
    (local.set $x (global.get $s0))
    (local.set $y (global.get $s1))
    (global.set $s0 (local.get $y))
    (local.set $x (i64.xor (local.get $x) (i64.shl (local.get $x) (i64.const 23))))
    (local.set $x (i64.xor (local.get $x) (i64.shr_u (local.get $x) (i64.const 17))))
    (local.set $x (i64.xor (local.get $x) (i64.xor (local.get $y) (i64.shr_u (local.get $y) (i64.const 26)))))
    (global.set $s1 (local.get $x))
    (i64.add (local.get $x) (local.get $y))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $acc i64)
    (global.set $s0 (i64.const 0x853c49e6748fea9b))
    (global.set $s1 (i64.const 0xda3e39cb94b95bdb))
    (loop $L
      (local.set $acc (i64.xor (i64.rotl (local.get $acc) (i64.const 7)) (call $next_u64)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 250000)))
    )
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)""",
    },
    {
        "feature": "mutable-globals",
        "case": "lexer-cursor-state",
        "name": "Byte-Stream Lexer with Global Cursor",
        "kind": "real-world-kernel",
        "description": "Synthesizes a 32 KiB structured text buffer and tokenizes it while tracking cursor, line, column, and token count in exported mutable globals.",
        "validate_features": "mutable-global",
        "spec_ops": ["export (mut i32)", "global.get", "global.set"],
        "wat": r"""(module
  (memory 1)
  (global $pos (export "lexer_pos") (mut i32) (i32.const 0))
  (global $line (export "lexer_line") (mut i32) (i32.const 1))
  (global $col (export "lexer_col") (mut i32) (i32.const 1))
  (global $tokens (export "lexer_tokens") (mut i32) (i32.const 0))

  (func $advance (result i32)
    (local $ch i32)
    (local.set $ch (i32.load8_u (global.get $pos)))
    (global.set $pos (i32.add (global.get $pos) (i32.const 1)))
    (if (i32.eq (local.get $ch) (i32.const 10))
      (then
        (global.set $line (i32.add (global.get $line) (i32.const 1)))
        (global.set $col (i32.const 1)))
      (else
        (global.set $col (i32.add (global.get $col) (i32.const 1)))))
    (local.get $ch)
  )

  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $ch i32) (local $hash i32) (local $in_tok i32)
    ;; Fill 32768 bytes of deterministic pseudo-source text
    (local.set $x (i32.const 0x243f6a88))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (local.set $ch (i32.and (i32.shr_u (local.get $x) (i32.const 24)) (i32.const 31)))
      (i32.store8 (local.get $i)
        (select (i32.const 10)
          (select (i32.const 32) (i32.add (i32.const 97) (i32.rem_u (local.get $ch) (i32.const 26)))
            (i32.lt_u (local.get $ch) (i32.const 5)))
          (i32.eq (local.get $ch) (i32.const 0))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    ;; Lex 4 passes
    (local.set $i (i32.const 0))
    (local.set $hash (i32.const 2166136261))
    (loop $pass
      (global.set $pos (i32.const 0))
      (global.set $line (i32.const 1))
      (global.set $col (i32.const 1))
      (global.set $tokens (i32.const 0))
      (local.set $in_tok (i32.const 0))
      (loop $scan
        (local.set $ch (call $advance))
        (if (i32.ge_u (local.get $ch) (i32.const 97))
          (then
            (if (i32.eqz (local.get $in_tok))
              (then
                (global.set $tokens (i32.add (global.get $tokens) (i32.const 1)))
                (local.set $in_tok (i32.const 1))))
            (local.set $hash (i32.mul (i32.xor (local.get $hash) (local.get $ch)) (i32.const 16777619))))
          (else
            (local.set $in_tok (i32.const 0))))
        (br_if $scan (i32.lt_u (global.get $pos) (i32.const 32768)))
      )
      (local.set $hash (i32.xor (local.get $hash) (i32.add (global.get $tokens) (i32.shl (global.get $line) (i32.const 8)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $pass (i32.lt_u (local.get $i) (i32.const 4)))
    )
    (i32.xor (local.get $hash) (global.get $col))
  )
)""",
    },
    {
        "feature": "mutable-globals",
        "case": "fp-pid-controller",
        "name": "Floating-Point PID Controller in Globals",
        "kind": "real-world-kernel",
        "description": "Closed-loop f32/f64 PID control simulation updating exported mutable floating-point globals across 200k timesteps.",
        "validate_features": "mutable-global",
        "spec_ops": ["export (mut f32)", "export (mut f64)", "global.get", "global.set"],
        "wat": r"""(module
  (global $integ (export "pid_integral") (mut f64) (f64.const 0.0))
  (global $prev_err (export "pid_prev_err") (mut f64) (f64.const 0.0))
  (global $plant (export "plant_pos") (mut f32) (f32.const 0.0))
  (global $vel (export "plant_vel") (mut f32) (f32.const 0.0))

  (func $tick (param $target f64)
    (local $err f64) (local $deriv f64) (local $ctrl f64)
    (local.set $err (f64.sub (local.get $target) (f64.promote_f32 (global.get $plant))))
    (global.set $integ (f64.add (f64.mul (global.get $integ) (f64.const 0.999)) (f64.mul (local.get $err) (f64.const 0.01))))
    (local.set $deriv (f64.sub (local.get $err) (global.get $prev_err)))
    (global.set $prev_err (local.get $err))
    (local.set $ctrl
      (f64.add
        (f64.mul (local.get $err) (f64.const 0.35))
        (f64.add (f64.mul (global.get $integ) (f64.const 0.12)) (f64.mul (local.get $deriv) (f64.const 0.08)))))
    (global.set $vel (f32.add (f32.mul (global.get $vel) (f32.const 0.96)) (f32.demote_f64 (f64.mul (local.get $ctrl) (f64.const 0.05)))))
    (global.set $plant (f32.add (global.get $plant) (global.get $vel)))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $target f64)
    (global.set $integ (f64.const 0.0))
    (global.set $prev_err (f64.const 0.0))
    (global.set $plant (f32.const 0.0))
    (global.set $vel (f32.const 0.0))
    (loop $L
      (local.set $target (select (f64.const 10.0) (f64.const -5.0) (i32.eqz (i32.and (local.get $i) (i32.const 1024)))))
      (call $tick (local.get $target))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 200000)))
    )
    (i32.xor
      (i32.reinterpret_f32 (global.get $plant))
      (i32.wrap_i64 (i64.reinterpret_f64 (global.get $integ))))
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 2. sign-extension (4 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "sign-extension",
        "case": "i32-extend-throughput",
        "name": "i32.extend8_s / i32.extend16_s Throughput",
        "kind": "instruction-stress",
        "description": "Data-dependent chain exercising i32.extend8_s and i32.extend16_s across 400k iterations.",
        "validate_features": "sign-extension",
        "spec_ops": ["i32.extend8_s", "i32.extend16_s"],
        "wat": r"""(module
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $acc i32)
    (local.set $x (i32.const 0x13579bdf))
    (loop $L
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (local.set $acc (i32.add (local.get $acc) (i32.extend8_s (local.get $x))))
      (local.set $acc (i32.sub (local.get $acc) (i32.extend16_s (i32.shr_u (local.get $x) (i32.const 8)))))
      (local.set $acc (i32.xor (local.get $acc) (i32.extend8_s (i32.shr_u (local.get $x) (i32.const 16)))))
      (local.set $acc (i32.add (local.get $acc) (i32.extend16_s (i32.shr_u (local.get $x) (i32.const 16)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 400000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "sign-extension",
        "case": "i64-extend-throughput",
        "name": "i64.extend8_s / 16_s / 32_s Throughput",
        "kind": "instruction-stress",
        "description": "64-bit sign-extension throughput chain exercising i64.extend8_s, i64.extend16_s, and i64.extend32_s.",
        "validate_features": "sign-extension",
        "spec_ops": ["i64.extend8_s", "i64.extend16_s", "i64.extend32_s"],
        "wat": r"""(module
  (func (export "run") (result i32)
    (local $i i32) (local $x i64) (local $acc i64)
    (local.set $x (i64.const 0x9e3779b97f4a7c15))
    (loop $L
      (local.set $x (i64.add (i64.mul (local.get $x) (i64.const 6364136223846793005)) (i64.const 1442695040888963407)))
      (local.set $acc (i64.add (local.get $acc) (i64.extend8_s (local.get $x))))
      (local.set $acc (i64.sub (local.get $acc) (i64.extend16_s (i64.shr_u (local.get $x) (i64.const 8)))))
      (local.set $acc (i64.add (local.get $acc) (i64.extend32_s (i64.shr_u (local.get $x) (i64.const 24)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 350000)))
    )
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)""",
    },
    {
        "feature": "sign-extension",
        "case": "pcm-audio-mix",
        "name": "Packed 8/16-bit Signed PCM Audio Mixer",
        "kind": "real-world-kernel",
        "description": "Unpacks packed 8-bit and 16-bit signed audio frames from 32-bit words via i32.extend8_s/extend16_s, applies stereo gain, and accumulates energy.",
        "validate_features": "sign-extension",
        "spec_ops": ["i32.extend8_s", "i32.extend16_s"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $w i32) (local $s0 i32) (local $s1 i32) (local $sum i32) (local $pass i32)
    ;; Synthesize 16384 bytes (4096 packed words) of audio data
    (local.set $x (i32.const 0x517cc1b7))
    (loop $fill
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $fill (i32.lt_u (local.get $i) (i32.const 16384)))
    )
    ;; Mix 32 passes over 4096 packed stereo frames
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $w (i32.load (local.get $i)))
        ;; Two signed 16-bit samples + two signed 8-bit sideband deltas
        (local.set $s0 (i32.add (i32.mul (i32.extend16_s (local.get $w)) (i32.const 3))
                                (i32.extend8_s (i32.shr_u (local.get $w) (i32.const 8)))))
        (local.set $s1 (i32.add (i32.mul (i32.extend16_s (i32.shr_u (local.get $w) (i32.const 16))) (i32.const 5))
                                (i32.extend8_s (i32.shr_u (local.get $w) (i32.const 24)))))
        (local.set $sum (i32.add (local.get $sum) (i32.shr_s (i32.add (local.get $s0) (local.get $s1)) (i32.const 3))))
        (local.set $i (i32.add (local.get $i) (i32.const 4)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 16384)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 48)))
    )
    (local.get $sum)
  )
)""",
    },
    {
        "feature": "sign-extension",
        "case": "delta-varint-decode",
        "name": "Signed Delta Time-Series Decoder",
        "kind": "real-world-kernel",
        "description": "Decodes mixed 8/16/32-bit signed deltas into a 64-bit cumulative time-series using i64.extend8_s, i64.extend16_s, and i64.extend32_s.",
        "validate_features": "sign-extension",
        "spec_ops": ["i64.extend8_s", "i64.extend16_s", "i64.extend32_s"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i64) (local $cur i64) (local $chk i64) (local $pass i32) (local $w i64)
    (local.set $x (i64.const 0x243f6a8885a308d3))
    (loop $fill
      (local.set $x (i64.add (i64.mul (local.get $x) (i64.const 6364136223846793005)) (i64.const 1)))
      (i64.store (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 8)))
      (br_if $fill (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $w (i64.load (local.get $i)))
        ;; Each 64-bit packet carries 1x i8 delta + 1x i16 delta + 1x i32 delta
        (local.set $cur (i64.add (local.get $cur) (i64.extend8_s (local.get $w))))
        (local.set $cur (i64.add (local.get $cur) (i64.extend16_s (i64.shr_u (local.get $w) (i64.const 8)))))
        (local.set $cur (i64.add (local.get $cur) (i64.extend32_s (i64.shr_u (local.get $w) (i64.const 24)))))
        (local.set $chk (i64.xor (i64.rotl (local.get $chk) (i64.const 5)) (local.get $cur)))
        (local.set $i (i32.add (local.get $i) (i32.const 8)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 40)))
    )
    (i32.xor (i32.wrap_i64 (local.get $chk)) (i32.wrap_i64 (i64.shr_u (local.get $chk) (i64.const 32))))
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 3. saturating-float-to-int (4 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "saturating-float-to-int",
        "case": "f32-trunc-sat-clamp",
        "name": "f32 Saturating Truncation Stress",
        "kind": "instruction-stress",
        "description": "Exercises i32.trunc_sat_f32_s/u and i64.trunc_sat_f32_s/u across normal values, out-of-range spikes, and negative inputs.",
        "validate_features": "saturating-float-to-int",
        "spec_ops": ["i32.trunc_sat_f32_s", "i32.trunc_sat_f32_u", "i64.trunc_sat_f32_s", "i64.trunc_sat_f32_u"],
        "wat": r"""(module
  (func (export "run") (result i32)
    (local $i i32) (local $f f32) (local $acc i64)
    (local.set $f (f32.const -1e10))
    (loop $L
      (local.set $acc (i64.xor (local.get $acc) (i64.extend_i32_u (i32.trunc_sat_f32_s (local.get $f)))))
      (local.set $acc (i64.add (local.get $acc) (i64.extend_i32_u (i32.trunc_sat_f32_u (local.get $f)))))
      (local.set $acc (i64.xor (local.get $acc) (i64.trunc_sat_f32_s (f32.mul (local.get $f) (f32.const 1e9)))))
      (local.set $acc (i64.add (local.get $acc) (i64.trunc_sat_f32_u (f32.neg (local.get $f)))))
      (local.set $f (f32.add (f32.mul (local.get $f) (f32.const -0.99993)) (f32.const 123456.75)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 200000)))
    )
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)""",
    },
    {
        "feature": "saturating-float-to-int",
        "case": "f64-trunc-sat-clamp",
        "name": "f64 Saturating Truncation Stress",
        "kind": "instruction-stress",
        "description": "Exercises i32.trunc_sat_f64_s/u and i64.trunc_sat_f64_s/u including NaN, +-Inf, and boundary-saturating doubles.",
        "validate_features": "saturating-float-to-int",
        "spec_ops": ["i32.trunc_sat_f64_s", "i32.trunc_sat_f64_u", "i64.trunc_sat_f64_s", "i64.trunc_sat_f64_u"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $d f64) (local $acc i64) (local $pass i32)
    ;; Populate 1024 doubles with mix of normal, huge, negative, +-Inf, and NaN
    (loop $init
      (if (i32.eqz (i32.and (local.get $i) (i32.const 31)))
        (then (f64.store (i32.shl (local.get $i) (i32.const 3)) (f64.const nan)))
        (else
          (if (i32.eq (i32.and (local.get $i) (i32.const 31)) (i32.const 1))
            (then (f64.store (i32.shl (local.get $i) (i32.const 3)) (f64.const inf)))
            (else
              (if (i32.eq (i32.and (local.get $i) (i32.const 31)) (i32.const 2))
                (then (f64.store (i32.shl (local.get $i) (i32.const 3)) (f64.const -inf)))
                (else
                  (f64.store (i32.shl (local.get $i) (i32.const 3))
                    (f64.mul (f64.sub (f64.convert_i32_s (local.get $i)) (f64.const 512.0)) (f64.const 1.5e15)))))))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 1024)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $d (f64.load (i32.shl (local.get $i) (i32.const 3))))
        (local.set $acc (i64.xor (local.get $acc) (i64.extend_i32_u (i32.trunc_sat_f64_s (local.get $d)))))
        (local.set $acc (i64.add (local.get $acc) (i64.extend_i32_u (i32.trunc_sat_f64_u (local.get $d)))))
        (local.set $acc (i64.xor (local.get $acc) (i64.trunc_sat_f64_s (local.get $d))))
        (local.set $acc (i64.add (local.get $acc) (i64.trunc_sat_f64_u (local.get $d))))
        (local.set $i (i32.add (local.get $i) (i32.const 1)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 1024)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 120)))
    )
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)""",
    },
    {
        "feature": "saturating-float-to-int",
        "case": "hdr-tonemap-quantize",
        "name": "HDR Image Tonemap & Pixel Quantization",
        "kind": "real-world-kernel",
        "description": "Reinhard-style HDR f32 RGB exposure/tonemap kernel quantizing 4096 pixels across 32 frames to integer RGB via i32.trunc_sat_f32_u.",
        "validate_features": "saturating-float-to-int",
        "spec_ops": ["i32.trunc_sat_f32_u", "i32.trunc_sat_f32_s"],
        "wat": r"""(module
  (memory 2)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $r f32) (local $g f32) (local $b f32) (local $pass i32) (local $chk i32)
    ;; 4096 RGB float pixels (49152 bytes)
    (local.set $x (i32.const 0x7654321))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (f32.store (local.get $i) (f32.mul (f32.convert_i32_s (i32.shr_s (local.get $x) (i32.const 16))) (f32.const 0.0005)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 49152)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $r (f32.load (local.get $i)))
        (local.set $g (f32.load (i32.add (local.get $i) (i32.const 4))))
        (local.set $b (f32.load (i32.add (local.get $i) (i32.const 8))))
        ;; Exposure + simple Reinhard curve -> scale to [0, 255] -> saturating trunc
        (local.set $r (f32.div (f32.mul (local.get $r) (f32.const 255.0)) (f32.add (f32.abs (local.get $r)) (f32.const 1.0))))
        (local.set $g (f32.div (f32.mul (local.get $g) (f32.const 255.0)) (f32.add (f32.abs (local.get $g)) (f32.const 1.0))))
        (local.set $b (f32.div (f32.mul (local.get $b) (f32.const 255.0)) (f32.add (f32.abs (local.get $b)) (f32.const 1.0))))
        (local.set $chk (i32.add (local.get $chk)
          (i32.xor (i32.trunc_sat_f32_u (local.get $r))
            (i32.xor (i32.shl (i32.trunc_sat_f32_u (local.get $g)) (i32.const 8))
                     (i32.shl (i32.trunc_sat_f32_s (local.get $b)) (i32.const 16))))))
        (local.set $i (i32.add (local.get $i) (i32.const 12)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 49152)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 32)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "saturating-float-to-int",
        "case": "audio-softclip-pcm",
        "name": "DSP Audio Soft-Clip to i32 PCM",
        "kind": "real-world-kernel",
        "description": "Applies gain overdrive and converts f32 audio samples with clipping spikes directly to signed i32 PCM via i32.trunc_sat_f32_s.",
        "validate_features": "saturating-float-to-int",
        "spec_ops": ["i32.trunc_sat_f32_s"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $s f32) (local $pass i32) (local $sum i32)
    (local.set $x (i32.const 0xabcdef01))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (f32.store (local.get $i) (f32.mul (f32.convert_i32_s (local.get $x)) (f32.const 1.5)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $s (f32.load (local.get $i)))
        (local.set $sum (i32.add (i32.rotl (local.get $sum) (i32.const 1)) (i32.trunc_sat_f32_s (f32.mul (local.get $s) (f32.const 1.25)))))
        (local.set $i (i32.add (local.get $i) (i32.const 4)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 48)))
    )
    (local.get $sum)
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 4. multi-value (5 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "multi-value",
        "case": "divmod-pair-calls",
        "name": "Multi-Return DivMod Pair Calls",
        "kind": "instruction-stress",
        "description": "Tight loop calling a multi-value (result i32 i32) divmod/mix helper to measure multi-return calling convention overhead.",
        "validate_features": "multi-value",
        "spec_ops": ["func (result i32 i32)"],
        "wat": r"""(module
  (func $divmod_mix (param $a i32) (param $b i32) (result i32 i32)
    (local $q i32) (local $r i32)
    (local.set $q (i32.div_u (local.get $a) (local.get $b)))
    (local.set $r (i32.rem_u (local.get $a) (local.get $b)))
    (i32.xor (local.get $q) (i32.const 0x5a5a5a5a))
    (i32.add (local.get $r) (i32.const 17))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $q i32) (local $r i32) (local $acc i32)
    (local.set $x (i32.const 0x12345678))
    (loop $L
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (call $divmod_mix (local.get $x) (i32.or (i32.and (local.get $i) (i32.const 255)) (i32.const 3)))
      (local.set $r)
      (local.set $q)
      (local.set $acc (i32.xor (i32.add (local.get $acc) (local.get $q)) (i32.shl (local.get $r) (i32.const 5))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 400000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "multi-value",
        "case": "extended-gcd-triple",
        "name": "Extended Euclidean GCD Returning Triples",
        "kind": "real-world-kernel",
        "description": "Recursive extended GCD returning (gcd, x, y) as a multi-value (result i64 i64 i64) triple over 25k coprime pairs.",
        "validate_features": "multi-value",
        "spec_ops": ["func (result i64 i64 i64)"],
        "wat": r"""(module
  (func $egcd (param $a i64) (param $b i64) (result i64 i64 i64)
    (local $g i64) (local $x i64) (local $y i64)
    (if (i64.eqz (local.get $b))
      (then
        (return (local.get $a) (i64.const 1) (i64.const 0))))
    (call $egcd (local.get $b) (i64.rem_s (local.get $a) (local.get $b)))
    (local.set $y) (local.set $x) (local.set $g)
    (local.get $g)
    (local.get $y)
    (i64.sub (local.get $x) (i64.mul (i64.div_s (local.get $a) (local.get $b)) (local.get $y)))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $a i64) (local $b i64) (local $g i64) (local $x i64) (local $y i64) (local $acc i64)
    (local.set $a (i64.const 1000003))
    (local.set $b (i64.const 618033))
    (loop $L
      (call $egcd (local.get $a) (local.get $b))
      (local.set $y) (local.set $x) (local.set $g)
      (local.set $acc (i64.xor (i64.add (local.get $acc) (local.get $g)) (i64.add (local.get $x) (local.get $y))))
      (local.set $a (i64.add (local.get $a) (i64.const 13)))
      (local.set $b (i64.add (local.get $b) (i64.const 7)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 20000)))
    )
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)""",
    },
    {
        "feature": "multi-value",
        "case": "block-if-multi-select",
        "name": "Multi-Value Block & If Stack Expressions",
        "kind": "instruction-stress",
        "description": "Stresses block (param ...)(result ...) and if (param ...)(result ...) carrying 3 values on the operand stack without local spills.",
        "validate_features": "multi-value",
        "spec_ops": ["block (param i32 i32 i32) (result i32 i32 i32)", "if (param i32 i32 i32) (result i32 i32 i32)"],
        "wat": r"""(module
  (func (export "run") (result i32)
    (local $i i32) (local $a i32) (local $b i32) (local $c i32)
    (local.set $a (i32.const 11))
    (local.set $b (i32.const 29))
    (local.set $c (i32.const 47))
    (loop $L
      (local.get $a) (local.get $b) (local.get $c)
      (block (param i32 i32 i32) (result i32 i32 i32)
        (i32.and (local.get $i) (i32.const 1))
        (if (param i32 i32 i32) (result i32 i32 i32)
          (then
            ;; (a, b, c) -> (b ^ c, c + a, a + 1)
            (local.set $c) (local.set $b) (local.set $a)
            (i32.xor (local.get $b) (local.get $c))
            (i32.add (local.get $c) (local.get $a))
            (i32.add (local.get $a) (i32.const 1)))
          (else
            ;; (a, b, c) -> (a + b, b ^ c, c - a)
            (local.set $c) (local.set $b) (local.set $a)
            (i32.add (local.get $a) (local.get $b))
            (i32.xor (local.get $b) (local.get $c))
            (i32.sub (local.get $c) (local.get $a)))))
      (local.set $c) (local.set $b) (local.set $a)
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 350000)))
    )
    (i32.xor (local.get $a) (i32.xor (local.get $b) (local.get $c)))
  )
)""",
    },
    {
        "feature": "multi-value",
        "case": "loop-carried-fib-matrix",
        "name": "Loop-Carried Multi-Value Recurrence",
        "kind": "real-world-kernel",
        "description": "4-value loop (param i64 i64 i64 i32) carrying Fibonacci/Lucas state purely across multi-value loop back-edges.",
        "validate_features": "multi-value",
        "spec_ops": ["loop (param i64 i64 i64 i32) (result i64)"],
        "wat": r"""(module
  (func (export "run") (result i32)
    (local $a i64) (local $b i64) (local $acc i64) (local $n i32)
    (i64.const 1) (i64.const 1) (i64.const 0) (i32.const 400000)
    (loop $L (param i64 i64 i64 i32) (result i64)
      (local.set $n) (local.set $acc) (local.set $b) (local.set $a)
      (local.set $acc (i64.xor (i64.rotl (local.get $acc) (i64.const 3)) (local.get $a)))
      (if (i32.gt_u (local.get $n) (i32.const 1))
        (then
          (local.get $b)
          (i64.add (local.get $a) (local.get $b))
          (local.get $acc)
          (i32.sub (local.get $n) (i32.const 1))
          (br $L)))
      (local.get $acc)
    )
    (local.set $acc)
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)""",
    },
    {
        "feature": "multi-value",
        "case": "complex-fft-butterfly",
        "name": "Complex (f64, f64) FFT Butterfly Helpers",
        "kind": "real-world-kernel",
        "description": "Complex multiplication and radix-2 butterfly step implemented via multi-value (result f64 f64) / (result f64 f64 f64 f64) functions.",
        "validate_features": "multi-value",
        "spec_ops": ["func (result f64 f64)", "func (result f64 f64 f64 f64)"],
        "wat": r"""(module
  (func $cmul (param $ar f64) (param $ai f64) (param $br f64) (param $bi f64) (result f64 f64)
    (f64.sub (f64.mul (local.get $ar) (local.get $br)) (f64.mul (local.get $ai) (local.get $bi)))
    (f64.add (f64.mul (local.get $ar) (local.get $bi)) (f64.mul (local.get $ai) (local.get $br)))
  )
  (func $butterfly (param $ur f64) (param $ui f64) (param $vr f64) (param $vi f64) (param $wr f64) (param $wi f64) (result f64 f64 f64 f64)
    (local $tr f64) (local $ti f64)
    (call $cmul (local.get $vr) (local.get $vi) (local.get $wr) (local.get $wi))
    (local.set $ti) (local.set $tr)
    (f64.add (local.get $ur) (local.get $tr))
    (f64.add (local.get $ui) (local.get $ti))
    (f64.sub (local.get $ur) (local.get $tr))
    (f64.sub (local.get $ui) (local.get $ti))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $ur f64) (local $ui f64) (local $vr f64) (local $vi f64)
    (local.set $ur (f64.const 1.0)) (local.set $ui (f64.const 0.25))
    (local.set $vr (f64.const -0.5)) (local.set $vi (f64.const 0.75))
    (loop $L
      ;; Multiply by unit-circle twiddle (0.99995, 0.0099998) and damp by 0.5 to prevent overflow
      (call $butterfly
        (f64.mul (local.get $ur) (f64.const 0.5)) (f64.mul (local.get $ui) (f64.const 0.5))
        (f64.mul (local.get $vr) (f64.const 0.5)) (f64.mul (local.get $vi) (f64.const 0.5))
        (f64.const 0.99995) (f64.const 0.0099998))
      (local.set $vi) (local.set $vr) (local.set $ui) (local.set $ur)
      ;; Re-inject small bias so signal stays non-zero
      (local.set $ur (f64.add (local.get $ur) (f64.const 0.01)))
      (local.set $vi (f64.sub (local.get $vi) (f64.const 0.005)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 400000)))
    )
    (i32.xor
      (i32.wrap_i64 (i64.reinterpret_f64 (local.get $ur)))
      (i32.wrap_i64 (i64.reinterpret_f64 (local.get $vi))))
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 5. bulk-memory (6 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "bulk-memory",
        "case": "memory-fill-small-chunks",
        "name": "Small-Chunk memory.fill Overhead",
        "kind": "instruction-stress",
        "description": "100k small variable-length (16-128 B) memory.fill calls stressing inline vs runtime-helper dispatch overhead.",
        "validate_features": "bulk-memory",
        "spec_ops": ["memory.fill"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $off i32) (local $len i32) (local $sum i32)
    (loop $L
      (local.set $off (i32.and (i32.mul (local.get $i) (i32.const 73)) (i32.const 32767)))
      (local.set $len (i32.add (i32.const 16) (i32.and (local.get $i) (i32.const 127))))
      (memory.fill (local.get $off) (i32.and (local.get $i) (i32.const 255)) (local.get $len))
      (local.set $sum (i32.add (local.get $sum) (i32.load8_u (i32.add (local.get $off) (i32.shr_u (local.get $len) (i32.const 1))))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 100000)))
    )
    (local.get $sum)
  )
)""",
    },
    {
        "feature": "bulk-memory",
        "case": "memory-fill-large-buf",
        "name": "Large-Buffer memory.fill Bandwidth",
        "kind": "instruction-stress",
        "description": "Repeated 128 KiB memory.fill operations measuring vectorized memset lowering throughput.",
        "validate_features": "bulk-memory",
        "spec_ops": ["memory.fill"],
        "wat": r"""(module
  (memory 4)
  (func (export "run") (result i32)
    (local $i i32) (local $chk i32)
    (loop $L
      (memory.fill (i32.const 0) (i32.xor (local.get $i) (i32.const 0xa5)) (i32.const 131072))
      (local.set $chk (i32.add (i32.rotl (local.get $chk) (i32.const 1)) (i32.load (i32.and (i32.mul (local.get $i) (i32.const 4093)) (i32.const 131068)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 160)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "bulk-memory",
        "case": "memory-copy-nonoverlap",
        "name": "Large Non-Overlapping memory.copy Bandwidth",
        "kind": "instruction-stress",
        "description": "Repeated 64 KiB ping-pong memory.copy between disjoint buffers measuring memcpy lowering throughput.",
        "validate_features": "bulk-memory",
        "spec_ops": ["memory.copy", "memory.fill"],
        "wat": r"""(module
  (memory 4)
  (func (export "run") (result i32)
    (local $i i32) (local $chk i32)
    ;; Seed first 64 KiB
    (loop $init
      (i32.store (local.get $i) (i32.mul (local.get $i) (i32.const 2654435761)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 65536)))
    )
    (local.set $i (i32.const 0))
    (loop $L
      (memory.copy (i32.const 65536) (i32.const 0) (i32.const 65536))
      (i32.store (i32.const 65536) (i32.add (i32.load (i32.const 65536)) (local.get $i)))
      (memory.copy (i32.const 0) (i32.const 65536) (i32.const 65536))
      (local.set $chk (i32.xor (local.get $chk) (i32.load (i32.and (i32.mul (local.get $i) (i32.const 1021)) (i32.const 65532)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 120)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "bulk-memory",
        "case": "memory-copy-overlap-shift",
        "name": "Gap-Buffer Overlapping memory.copy Shift",
        "kind": "real-world-kernel",
        "description": "Text-editor gap-buffer simulation shifting overlapping 4 KiB slices forward and backward via memory.copy (memmove semantics).",
        "validate_features": "bulk-memory",
        "spec_ops": ["memory.copy"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $chk i32)
    (loop $init
      (i32.store8 (local.get $i) (i32.xor (local.get $i) (i32.shr_u (local.get $i) (i32.const 5))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 16384)))
    )
    (local.set $i (i32.const 0))
    (loop $L
      ;; Shift 4096 bytes right by 13 (overlapping dst > src)
      (memory.copy (i32.const 1013) (i32.const 1000) (i32.const 4096))
      (i32.store8 (i32.const 1000) (local.get $i))
      ;; Shift 4096 bytes left by 13 (overlapping dst < src)
      (memory.copy (i32.const 1000) (i32.const 1013) (i32.const 4096))
      (local.set $chk (i32.xor (i32.rotl (local.get $chk) (i32.const 3)) (i32.load (i32.add (i32.const 1000) (i32.and (i32.shl (local.get $i) (i32.const 2)) (i32.const 4092))))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 2500)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "bulk-memory",
        "case": "memory-init-tile-blit",
        "name": "Passive Segment Sprite/Tile Blitter",
        "kind": "real-world-kernel",
        "description": "Blits a 64-byte passive data segment sprite repeatedly into a 32 KiB framebuffer via memory.init and hashes the result.",
        "validate_features": "bulk-memory",
        "spec_ops": ["passive data", "memory.init"],
        "wat": r"""(module
  (memory 1)
  (data $tile
    "\01\02\03\04\05\06\07\08\11\12\13\14\15\16\17\18"
    "\21\22\23\24\25\26\27\28\31\32\33\34\35\36\37\38"
    "\41\42\43\44\45\46\47\48\51\52\53\54\55\56\57\58"
    "\61\62\63\64\65\66\67\68\71\72\73\74\75\76\77\78")
  (func (export "run") (result i32)
    (local $i i32) (local $dst i32) (local $src i32) (local $len i32) (local $chk i32)
    (loop $L
      (local.set $dst (i32.and (i32.mul (local.get $i) (i32.const 37)) (i32.const 32703)))
      (local.set $src (i32.and (local.get $i) (i32.const 31)))
      (local.set $len (i32.sub (i32.const 64) (local.get $src)))
      (memory.init $tile (local.get $dst) (local.get $src) (local.get $len))
      (local.set $chk (i32.add (local.get $chk) (i32.load (local.get $dst))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 50000)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "bulk-memory",
        "case": "table-copy-init-dispatch",
        "name": "Bulk Table Init & Copy Dispatch",
        "kind": "instruction-stress",
        "description": "Re-initializes and copies slices of a 64-entry function table via table.init and table.copy, dispatching indirect calls.",
        "validate_features": "bulk-memory",
        "spec_ops": ["passive elem", "table.init", "table.copy"],
        "wat": r"""(module
  (type $fn (func (param i32) (result i32)))
  (table 64 funcref)
  (elem $e func $f0 $f1 $f2 $f3)
  (func $f0 (type $fn) (i32.add (local.get 0) (i32.const 3)))
  (func $f1 (type $fn) (i32.xor (local.get 0) (i32.const 0x55)))
  (func $f2 (type $fn) (i32.mul (local.get 0) (i32.const 7)))
  (func $f3 (type $fn) (i32.sub (local.get 0) (i32.const 11)))

  (func (export "run") (result i32)
    (local $i i32) (local $acc i32)
    (local.set $acc (i32.const 17))
    (loop $L
      (table.init $e (i32.const 0) (i32.const 0) (i32.const 4))
      (table.copy (i32.const 4) (i32.const 0) (i32.const 4))
      (table.copy (i32.const 8) (i32.const 0) (i32.const 8))
      (table.copy (i32.const 16) (i32.const 0) (i32.const 16))
      (local.set $acc (call_indirect (type $fn) (local.get $acc) (i32.and (local.get $i) (i32.const 31))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 3000)))
    )
    (local.get $acc)
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 6. reference-types (5 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "reference-types",
        "case": "table-get-set-churn",
        "name": "funcref table.get / table.set Churn",
        "kind": "instruction-stress",
        "description": "High-frequency table.get, table.set, ref.func, ref.null, and ref.is_null operations rotating handlers in a 64-slot funcref table.",
        "validate_features": "reference-types",
        "spec_ops": ["table.get", "table.set", "ref.func", "ref.null", "ref.is_null"],
        "wat": r"""(module
  (table $t 64 funcref)
  (elem declare func $h0 $h1)
  (func $h0 (param i32) (result i32) (i32.add (local.get 0) (i32.const 1)))
  (func $h1 (param i32) (result i32) (i32.add (local.get 0) (i32.const 2)))

  (func (export "run") (result i32)
    (local $i i32) (local $idx i32) (local $r funcref) (local $cnt i32)
    (table.fill $t (i32.const 0) (ref.null func) (i32.const 64))
    (loop $L
      (local.set $idx (i32.and (local.get $i) (i32.const 63)))
      (local.set $r (table.get $t (local.get $idx)))
      (if (ref.is_null (local.get $r))
        (then
          (table.set $t (local.get $idx) (select (result funcref) (ref.func $h0) (ref.func $h1) (i32.and (local.get $i) (i32.const 1))))
          (local.set $cnt (i32.add (local.get $cnt) (i32.const 1))))
        (else
          (table.set $t (i32.and (i32.add (local.get $idx) (i32.const 7)) (i32.const 63)) (local.get $r))
          (table.set $t (local.get $idx) (ref.null func))
          (local.set $cnt (i32.xor (local.get $cnt) (local.get $idx)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 40000)))
    )
    (local.get $cnt)
  )
)""",
    },
    {
        "feature": "reference-types",
        "case": "multi-table-call-indirect",
        "name": "Multi-Table Plugin Pipeline Dispatch",
        "kind": "real-world-kernel",
        "description": "Dispatches data through 3 separate funcref tables (decode, transform, hash) using call_indirect with explicit table indices.",
        "validate_features": "reference-types",
        "spec_ops": ["multiple tables", "call_indirect (table $t)"],
        "wat": r"""(module
  (type $op (func (param i32) (result i32)))
  (table $t_dec 4 funcref)
  (table $t_xform 4 funcref)
  (table $t_hash 4 funcref)
  (elem (table $t_dec) (i32.const 0) func $d0 $d1 $d2 $d3)
  (elem (table $t_xform) (i32.const 0) func $x0 $x1 $x2 $x3)
  (elem (table $t_hash) (i32.const 0) func $h0 $h1 $h2 $h3)

  (func $d0 (type $op) (i32.add (local.get 0) (i32.const 13)))
  (func $d1 (type $op) (i32.xor (local.get 0) (i32.const 0x33)))
  (func $d2 (type $op) (i32.rotl (local.get 0) (i32.const 3)))
  (func $d3 (type $op) (i32.sub (local.get 0) (i32.const 7)))

  (func $x0 (type $op) (i32.mul (local.get 0) (i32.const 5)))
  (func $x1 (type $op) (i32.xor (local.get 0) (i32.shr_u (local.get 0) (i32.const 4))))
  (func $x2 (type $op) (i32.add (local.get 0) (i32.const 101)))
  (func $x3 (type $op) (i32.rotr (local.get 0) (i32.const 5)))

  (func $h0 (type $op) (i32.mul (local.get 0) (i32.const 16777619)))
  (func $h1 (type $op) (i32.xor (local.get 0) (i32.const 0x9e3779b9)))
  (func $h2 (type $op) (i32.add (local.get 0) (i32.shl (local.get 0) (i32.const 7))))
  (func $h3 (type $op) (i32.xor (local.get 0) (i32.shr_u (local.get 0) (i32.const 11))))

  (func (export "run") (result i32)
    (local $i i32) (local $v i32)
    (local.set $v (i32.const 0x12345))
    (loop $L
      (local.set $v (call_indirect $t_dec (type $op) (local.get $v) (i32.and (local.get $i) (i32.const 3))))
      (local.set $v (call_indirect $t_xform (type $op) (local.get $v) (i32.and (i32.shr_u (local.get $i) (i32.const 2)) (i32.const 3))))
      (local.set $v (call_indirect $t_hash (type $op) (local.get $v) (i32.and (i32.shr_u (local.get $i) (i32.const 4)) (i32.const 3))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 80000)))
    )
    (local.get $v)
  )
)""",
    },
    {
        "feature": "reference-types",
        "case": "table-grow-dynamic-dispatch",
        "name": "Dynamic Table Grow & Fill Registry",
        "kind": "real-world-kernel",
        "description": "Grows a funcref table dynamically via table.grow, populates slots with table.fill/table.set, and dispatches across registered handlers.",
        "validate_features": "reference-types",
        "spec_ops": ["table.grow", "table.size", "table.fill", "table.set"],
        "wat": r"""(module
  (type $fn (func (param i32) (result i32)))
  (table $reg 4 256 funcref)
  (elem declare func $f0 $f1)
  (func $f0 (type $fn) (i32.add (i32.mul (local.get 0) (i32.const 3)) (i32.const 1)))
  (func $f1 (type $fn) (i32.xor (local.get 0) (i32.const 0x27d4eb2d)))

  (func (export "run") (result i32)
    (local $i i32) (local $sz i32) (local $acc i32)
    ;; Ensure table is grown to 128 entries (idempotent across repeated run() calls)
    (if (i32.lt_u (table.size $reg) (i32.const 128))
      (then
        (drop (table.grow $reg (ref.func $f0) (i32.sub (i32.const 128) (table.size $reg))))))
    (table.fill $reg (i32.const 0) (ref.func $f0) (i32.const 64))
    (table.fill $reg (i32.const 64) (ref.func $f1) (i32.const 64))
    (local.set $sz (table.size $reg))
    (local.set $acc (local.get $sz))
    (loop $L
      (local.set $acc (call_indirect $reg (type $fn) (local.get $acc) (i32.and (local.get $i) (i32.const 127))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 400000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "reference-types",
        "case": "funcref-select-pipeline",
        "name": "Typed select (result funcref) Routing",
        "kind": "instruction-stress",
        "description": "Branchless routing between 4 funcref handlers using typed select (result funcref) stored into a staging table slot.",
        "validate_features": "reference-types",
        "spec_ops": ["select (result funcref)", "ref.func", "table.set", "call_indirect"],
        "wat": r"""(module
  (type $fn (func (param i32) (result i32)))
  (table $slot 1 funcref)
  (elem declare func $a $b $c $d)
  (func $a (type $fn) (i32.add (local.get 0) (i32.const 7)))
  (func $b (type $fn) (i32.xor (local.get 0) (i32.const 0x1337)))
  (func $c (type $fn) (i32.rotl (local.get 0) (i32.const 5)))
  (func $d (type $fn) (i32.sub (local.get 0) (i32.const 3)))

  (func (export "run") (result i32)
    (local $i i32) (local $v i32) (local $r1 funcref) (local $r2 funcref)
    (local.set $v (i32.const 42))
    (loop $L
      (local.set $r1 (select (result funcref) (ref.func $a) (ref.func $b) (i32.and (local.get $v) (i32.const 1))))
      (local.set $r2 (select (result funcref) (ref.func $c) (ref.func $d) (i32.and (local.get $v) (i32.const 2))))
      (table.set $slot (i32.const 0) (select (result funcref) (local.get $r1) (local.get $r2) (i32.and (local.get $i) (i32.const 1))))
      (local.set $v (call_indirect $slot (type $fn) (local.get $v) (i32.const 0)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 100000)))
    )
    (local.get $v)
  )
)""",
    },
    {
        "feature": "reference-types",
        "case": "externref-slot-ring",
        "name": "externref Table Fill, Copy & Null-Check",
        "kind": "instruction-stress",
        "description": "Manages a 256-slot externref table using ref.null extern, table.fill, table.copy, table.get, and ref.is_null.",
        "validate_features": "reference-types",
        "spec_ops": ["externref", "ref.null extern", "table.fill", "table.copy", "table.get", "ref.is_null"],
        "wat": r"""(module
  (table $ext 256 externref)
  (func (export "run") (result i32)
    (local $i i32) (local $j i32) (local $cnt i32)
    (loop $outer
      (table.fill $ext (i32.const 0) (ref.null extern) (i32.const 128))
      (table.copy $ext $ext (i32.const 128) (i32.const 0) (i32.const 128))
      (local.set $j (i32.const 0))
      (loop $scan
        (local.set $cnt (i32.add (local.get $cnt) (ref.is_null (table.get $ext (local.get $j)))))
        (local.set $j (i32.add (local.get $j) (i32.const 4)))
        (br_if $scan (i32.lt_u (local.get $j) (i32.const 256)))
      )
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $i) (i32.const 1200)))
    )
    (local.get $cnt)
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 7. simd (12 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "simd",
        "case": "f32x4-dot-product",
        "name": "SIMD f32x4 Vector Dot Product",
        "kind": "real-world-kernel",
        "description": "Computes 4-wide float32 dot products over two 16 KiB vectors across 64 passes using v128.load, f32x4.mul, and f32x4.add.",
        "validate_features": "simd",
        "spec_ops": ["v128.load", "f32x4.mul", "f32x4.add", "f32x4.extract_lane"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $pass i32) (local $x i32) (local $acc v128) (local $sum f32)
    ;; Vector A at 0..16384, Vector B at 16384..32768 (4096 f32 each)
    (local.set $x (i32.const 0x1234567))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (f32.store (local.get $i) (f32.mul (f32.convert_i32_s (i32.shr_s (local.get $x) (i32.const 16))) (f32.const 0.0001)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (loop $outer
      (local.set $acc (v128.const f32x4 0.0 0.0 0.0 0.0))
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $acc (f32x4.add (local.get $acc)
          (f32x4.mul (v128.load (local.get $i)) (v128.load (i32.add (local.get $i) (i32.const 16384))))))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 16384)))
      )
      (local.set $sum (f32.add (local.get $sum)
        (f32.add
          (f32.add (f32x4.extract_lane 0 (local.get $acc)) (f32x4.extract_lane 1 (local.get $acc)))
          (f32.add (f32x4.extract_lane 2 (local.get $acc)) (f32x4.extract_lane 3 (local.get $acc))))))
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 384)))
    )
    (i32.reinterpret_f32 (local.get $sum))
  )
)""",
    },
    {
        "feature": "simd",
        "case": "f32x4-matmul-4x4",
        "name": "SIMD 4x4 Matrix-Vector Batch Transform",
        "kind": "real-world-kernel",
        "description": "Transforms 2048 4D vertices through a 4x4 projection matrix across 48 frames using f32x4.splat, f32x4.mul, and f32x4.add.",
        "validate_features": "simd",
        "spec_ops": ["f32x4.splat", "f32x4.mul", "f32x4.add", "v128.load", "v128.store"],
        "wat": r"""(module
  (memory 2)
  (func (export "run") (result i32)
    (local $i i32) (local $pass i32) (local $x i32)
    (local $c0 v128) (local $c1 v128) (local $c2 v128) (local $c3 v128)
    (local $v v128) (local $out v128) (local $acc v128)
    ;; Matrix columns
    (local.set $c0 (v128.const f32x4 0.99 0.01 -0.02 0.005))
    (local.set $c1 (v128.const f32x4 -0.01 0.98 0.015 0.002))
    (local.set $c2 (v128.const f32x4 0.02 -0.015 0.97 0.003))
    (local.set $c3 (v128.const f32x4 0.001 0.002 0.003 1.0))
    ;; 2048 vec4s = 32768 bytes
    (local.set $x (i32.const 0x31415926))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (f32.store (local.get $i) (f32.mul (f32.convert_i32_s (i32.shr_s (local.get $x) (i32.const 18))) (f32.const 0.001)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (local.set $acc (v128.const f32x4 0.0 0.0 0.0 0.0))
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $v (v128.load (local.get $i)))
        (local.set $out
          (f32x4.add
            (f32x4.add
              (f32x4.mul (local.get $c0) (f32x4.splat (f32x4.extract_lane 0 (local.get $v))))
              (f32x4.mul (local.get $c1) (f32x4.splat (f32x4.extract_lane 1 (local.get $v)))))
            (f32x4.add
              (f32x4.mul (local.get $c2) (f32x4.splat (f32x4.extract_lane 2 (local.get $v))))
              (f32x4.mul (local.get $c3) (f32x4.splat (f32x4.extract_lane 3 (local.get $v)))))))
        (v128.store (i32.add (local.get $i) (i32.const 32768)) (local.get $out))
        (local.set $acc (f32x4.add (local.get $acc) (local.get $out)))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 48)))
    )
    (i32.xor
      (i32.reinterpret_f32 (f32x4.extract_lane 0 (local.get $acc)))
      (i32.reinterpret_f32 (f32x4.extract_lane 3 (local.get $acc))))
  )
)""",
    },
    {
        "feature": "simd",
        "case": "f64x2-nbody-step",
        "name": "SIMD f64x2 Gravitational Pairwise Kernel",
        "kind": "real-world-kernel",
        "description": "2-wide double-precision N-body pairwise gravity step exercising f64x2.sub, f64x2.mul, f64x2.sqrt, and f64x2.div.",
        "validate_features": "simd",
        "spec_ops": ["f64x2.sub", "f64x2.mul", "f64x2.add", "f64x2.sqrt", "f64x2.div"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $j i32) (local $p0 v128) (local $p1 v128) (local $d v128) (local $r2 v128) (local $inv v128) (local $acc v128)
    ;; 256 2D bodies (x, y) as f64x2 = 4096 bytes
    (loop $init
      (f64.store (i32.shl (local.get $i) (i32.const 4)) (f64.add (f64.convert_i32_s (local.get $i)) (f64.const 0.5)))
      (f64.store (i32.add (i32.shl (local.get $i) (i32.const 4)) (i32.const 8)) (f64.mul (f64.convert_i32_s (local.get $i)) (f64.const -0.75)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 256)))
    )
    (local.set $acc (v128.const f64x2 0.0 0.0))
    (local.set $i (i32.const 0))
    (loop $outer
      (local.set $p0 (v128.load (i32.shl (local.get $i) (i32.const 4))))
      (local.set $j (i32.add (local.get $i) (i32.const 1)))
      (loop $inner
        (if (i32.lt_u (local.get $j) (i32.const 256))
          (then
            (local.set $p1 (v128.load (i32.shl (local.get $j) (i32.const 4))))
            (local.set $d (f64x2.sub (local.get $p1) (local.get $p0)))
            (local.set $r2 (f64x2.add (f64x2.mul (local.get $d) (local.get $d)) (v128.const f64x2 0.25 0.25)))
            (local.set $inv (f64x2.div (v128.const f64x2 0.01 0.01) (f64x2.mul (local.get $r2) (f64x2.sqrt (local.get $r2)))))
            (local.set $acc (f64x2.add (local.get $acc) (f64x2.mul (local.get $d) (local.get $inv))))
            (local.set $j (i32.add (local.get $j) (i32.const 1)))
            (br $inner)))
      )
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $i) (i32.const 256)))
    )
    (i32.xor
      (i32.wrap_i64 (i64.reinterpret_f64 (f64x2.extract_lane 0 (local.get $acc))))
      (i32.wrap_i64 (i64.reinterpret_f64 (f64x2.extract_lane 1 (local.get $acc)))))
  )
)""",
    },
    {
        "feature": "simd",
        "case": "i8x16-ascii-utf8-scan",
        "name": "SIMD i8x16 ASCII & Delimiter Scanner",
        "kind": "real-world-kernel",
        "description": "Scans 32 KiB JSON-like byte buffers 64 times counting quotes, commas, newlines, and non-ASCII bytes using i8x16.eq, i8x16.bitmask, and v128.any_true.",
        "validate_features": "simd",
        "spec_ops": ["i8x16.eq", "i8x16.bitmask", "v128.or", "v128.any_true"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $pass i32) (local $v v128) (local $m v128) (local $cnt i32)
    (local $q v128) (local $c v128) (local $nl v128)
    (local.set $q (v128.const i8x16 34 34 34 34 34 34 34 34 34 34 34 34 34 34 34 34))
    (local.set $c (v128.const i8x16 44 44 44 44 44 44 44 44 44 44 44 44 44 44 44 44))
    (local.set $nl (v128.const i8x16 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10 10))
    (local.set $x (i32.const 0x89abcdef))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store (local.get $i) (i32.and (local.get $x) (i32.const 0x7f7f7f7f)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $v (v128.load (local.get $i)))
        (local.set $m (v128.or (i8x16.eq (local.get $v) (local.get $q))
                      (v128.or (i8x16.eq (local.get $v) (local.get $c))
                               (i8x16.eq (local.get $v) (local.get $nl)))))
        (if (v128.any_true (local.get $m))
          (then
            (local.set $cnt (i32.add (local.get $cnt) (i32.popcnt (i8x16.bitmask (local.get $m)))))))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 200)))
    )
    (local.get $cnt)
  )
)""",
    },
    {
        "feature": "simd",
        "case": "i8x16-swizzle-lut",
        "name": "SIMD i8x16.swizzle Nibble Popcount LUT",
        "kind": "real-world-kernel",
        "description": "Vectorized Harley-Seal / nibble-LUT byte popcount over 32 KiB x 64 passes using i8x16.swizzle and i16x8.extadd_pairwise_i8x16_u.",
        "validate_features": "simd",
        "spec_ops": ["i8x16.swizzle", "v128.and", "i8x16.shr_u", "i16x8.extadd_pairwise_i8x16_u"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $pass i32)
    (local $lut v128) (local $mask v128) (local $v v128) (local $p v128) (local $acc v128)
    (local.set $lut (v128.const i8x16 0 1 1 2 1 2 2 3 1 2 2 3 2 3 3 4))
    (local.set $mask (v128.const i8x16 15 15 15 15 15 15 15 15 15 15 15 15 15 15 15 15))
    (local.set $x (i32.const 0xdeadbeef))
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
          (i8x16.swizzle (local.get $lut) (v128.and (local.get $v) (local.get $mask)))
          (i8x16.swizzle (local.get $lut) (v128.and (i8x16.shr_u (local.get $v) (i32.const 4)) (local.get $mask)))))
        (local.set $acc (i32x4.add (local.get $acc) (i32x4.extadd_pairwise_i16x8_u (i16x8.extadd_pairwise_i8x16_u (local.get $p)))))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 64)))
    )
    (i32.add
      (i32.add (i32x4.extract_lane 0 (local.get $acc)) (i32x4.extract_lane 1 (local.get $acc)))
      (i32.add (i32x4.extract_lane 2 (local.get $acc)) (i32x4.extract_lane 3 (local.get $acc))))
  )
)""",
    },
    {
        "feature": "simd",
        "case": "i16x8-rgba-grayscale",
        "name": "SIMD i16x8 Image Blend & Narrow",
        "kind": "real-world-kernel",
        "description": "Widens 8-bit pixel planes to i16x8, applies weighted fixed-point blend with i16x8.q15mulr_sat_s, and narrows back with i8x16.narrow_i16x8_u.",
        "validate_features": "simd",
        "spec_ops": ["i16x8.extend_low_i8x16_u", "i16x8.extend_high_i8x16_u", "i16x8.q15mulr_sat_s", "i8x16.narrow_i16x8_u"],
        "wat": r"""(module
  (memory 2)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $pass i32)
    (local $a v128) (local $b v128) (local $lo v128) (local $hi v128) (local $w1 v128) (local $w2 v128) (local $chk i32)
    (local.set $w1 (v128.const i16x8 20000 20000 20000 20000 20000 20000 20000 20000))
    (local.set $w2 (v128.const i16x8 12767 12767 12767 12767 12767 12767 12767 12767))
    (local.set $x (i32.const 0x22446688))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 65536)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $a (v128.load (local.get $i)))
        (local.set $b (v128.load (i32.add (local.get $i) (i32.const 32768))))
        (local.set $lo (i16x8.add_sat_u
          (i16x8.q15mulr_sat_s (i16x8.extend_low_i8x16_u (local.get $a)) (local.get $w1))
          (i16x8.q15mulr_sat_s (i16x8.extend_low_i8x16_u (local.get $b)) (local.get $w2))))
        (local.set $hi (i16x8.add_sat_u
          (i16x8.q15mulr_sat_s (i16x8.extend_high_i8x16_u (local.get $a)) (local.get $w1))
          (i16x8.q15mulr_sat_s (i16x8.extend_high_i8x16_u (local.get $b)) (local.get $w2))))
        (v128.store (i32.add (local.get $i) (i32.const 65536)) (i8x16.narrow_i16x8_u (local.get $lo) (local.get $hi)))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $chk (i32.xor (local.get $chk) (i32.load (i32.add (i32.const 65536) (i32.shl (local.get $pass) (i32.const 6))))))
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 150)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "simd",
        "case": "i16x8-fir-filter",
        "name": "SIMD 8-Tap Integer FIR Audio Filter",
        "kind": "real-world-kernel",
        "description": "8-tap 16-bit integer FIR filter over 8192 samples x 32 passes using i32x4.dot_i16x8_s.",
        "validate_features": "simd",
        "spec_ops": ["i32x4.dot_i16x8_s", "i32x4.add", "i32x4.shr_s"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $pass i32)
    (local $k0 v128) (local $k1 v128) (local $s0 v128) (local $s1 v128) (local $acc v128)
    (local.set $k0 (v128.const i16x8 12 -34 78 -120 256 -120 78 -34))
    (local.set $k1 (v128.const i16x8 -16 48 -96 192 192 -96 48 -16))
    (local.set $x (i32.const 0x10203040))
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
        (local.set $s0 (v128.load (local.get $i)))
        (local.set $s1 (v128.load (i32.add (local.get $i) (i32.const 2))))
        (local.set $acc (i32x4.add (local.get $acc)
          (i32x4.shr_s
            (i32x4.add (i32x4.dot_i16x8_s (local.get $s0) (local.get $k0))
                       (i32x4.dot_i16x8_s (local.get $s1) (local.get $k1)))
            (i32.const 8))))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32752)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 64)))
    )
    (i32.xor
      (i32.xor (i32x4.extract_lane 0 (local.get $acc)) (i32x4.extract_lane 1 (local.get $acc)))
      (i32.xor (i32x4.extract_lane 2 (local.get $acc)) (i32x4.extract_lane 3 (local.get $acc))))
  )
)""",
    },
    {
        "feature": "simd",
        "case": "i32x4-chacha-quarter",
        "name": "SIMD 4-Way ChaCha20 ARX Quarter-Round",
        "kind": "real-world-kernel",
        "description": "4-lane parallel ChaCha20-style ARX cipher rounds exercising i32x4.add, v128.xor, i32x4.shl, and i32x4.shr_u.",
        "validate_features": "simd",
        "spec_ops": ["i32x4.add", "v128.xor", "i32x4.shl", "i32x4.shr_u", "v128.or"],
        "wat": r"""(module
  (func (export "run") (result i32)
    (local $i i32) (local $a v128) (local $b v128) (local $c v128) (local $d v128) (local $t v128)
    (local.set $a (v128.const i32x4 0x61707865 0x3320646e 0x79622d32 0x6b206574))
    (local.set $b (v128.const i32x4 0x03020100 0x07060504 0x0b0a0908 0x0f0e0d0c))
    (local.set $c (v128.const i32x4 0x13121110 0x17161514 0x1b1a1918 0x1f1e1d1c))
    (local.set $d (v128.const i32x4 0x00000001 0x09000000 0x4a000000 0x00000000))
    (loop $L
      ;; a += b; d ^= a; d <<<= 16
      (local.set $a (i32x4.add (local.get $a) (local.get $b)))
      (local.set $t (v128.xor (local.get $d) (local.get $a)))
      (local.set $d (v128.or (i32x4.shl (local.get $t) (i32.const 16)) (i32x4.shr_u (local.get $t) (i32.const 16))))
      ;; c += d; b ^= c; b <<<= 12
      (local.set $c (i32x4.add (local.get $c) (local.get $d)))
      (local.set $t (v128.xor (local.get $b) (local.get $c)))
      (local.set $b (v128.or (i32x4.shl (local.get $t) (i32.const 12)) (i32x4.shr_u (local.get $t) (i32.const 20))))
      ;; a += b; d ^= a; d <<<= 8
      (local.set $a (i32x4.add (local.get $a) (local.get $b)))
      (local.set $t (v128.xor (local.get $d) (local.get $a)))
      (local.set $d (v128.or (i32x4.shl (local.get $t) (i32.const 8)) (i32x4.shr_u (local.get $t) (i32.const 24))))
      ;; c += d; b ^= c; b <<<= 7
      (local.set $c (i32x4.add (local.get $c) (local.get $d)))
      (local.set $t (v128.xor (local.get $b) (local.get $c)))
      (local.set $b (v128.or (i32x4.shl (local.get $t) (i32.const 7)) (i32x4.shr_u (local.get $t) (i32.const 25))))
      ;; rotate lane alignment
      (local.set $b (i8x16.shuffle 4 5 6 7 8 9 10 11 12 13 14 15 0 1 2 3 (local.get $b) (local.get $b)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 60000)))
    )
    (local.set $a (v128.xor (v128.xor (local.get $a) (local.get $b)) (v128.xor (local.get $c) (local.get $d))))
    (i32.xor
      (i32.xor (i32x4.extract_lane 0 (local.get $a)) (i32x4.extract_lane 1 (local.get $a)))
      (i32.xor (i32x4.extract_lane 2 (local.get $a)) (i32x4.extract_lane 3 (local.get $a))))
  )
)""",
    },
    {
        "feature": "simd",
        "case": "i64x2-bitmix-hash",
        "name": "SIMD i64x2 SplitMix64 & Bitselect Hash",
        "kind": "instruction-stress",
        "description": "2-wide 64-bit integer multiply-shift-xor mixing with i64x2.mul, i64x2.shr_u, i64x2.shl, and v128.bitselect.",
        "validate_features": "simd",
        "spec_ops": ["i64x2.mul", "i64x2.add", "i64x2.shr_u", "v128.xor", "v128.bitselect"],
        "wat": r"""(module
  (func (export "run") (result i32)
    (local $i i32) (local $z v128) (local $m1 v128) (local $m2 v128) (local $acc v128)
    (local.set $z (v128.const i64x2 0x9e3779b97f4a7c15 0xbf58476d1ce4e5b9))
    (local.set $m1 (v128.const i64x2 0xbf58476d1ce4e5b9 0x94d049bb133111eb))
    (local.set $m2 (v128.const i64x2 0x94d049bb133111eb 0x9e3779b97f4a7c15))
    (local.set $acc (v128.const i64x2 0 0))
    (loop $L
      (local.set $z (i64x2.add (local.get $z) (v128.const i64x2 0x9e3779b97f4a7c15 0x517cc1b727220a95)))
      (local.set $z (i64x2.mul (v128.xor (local.get $z) (i64x2.shr_u (local.get $z) (i32.const 30))) (local.get $m1)))
      (local.set $z (i64x2.mul (v128.xor (local.get $z) (i64x2.shr_u (local.get $z) (i32.const 27))) (local.get $m2)))
      (local.set $acc (v128.xor (local.get $acc) (v128.bitselect (local.get $z) (i64x2.shl (local.get $acc) (i32.const 1)) (local.get $m1))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 40000)))
    )
    (i32.xor
      (i32.wrap_i64 (i64x2.extract_lane 0 (local.get $acc)))
      (i32.wrap_i64 (i64x2.extract_lane 1 (local.get $acc))))
  )
)""",
    },
    {
        "feature": "simd",
        "case": "v128-shuffle-transpose",
        "name": "SIMD 4x4 i32 Matrix Transpose via Shuffle",
        "kind": "real-world-kernel",
        "description": "In-place 4x4 block matrix transpose over 512 blocks x 64 passes using i8x16.shuffle.",
        "validate_features": "simd",
        "spec_ops": ["i8x16.shuffle", "v128.load", "v128.store"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $pass i32)
    (local $r0 v128) (local $r1 v128) (local $r2 v128) (local $r3 v128)
    (local $t0 v128) (local $t1 v128) (local $t2 v128) (local $t3 v128)
    (local $chk i32)
    ;; 512 4x4 i32 blocks = 32768 bytes
    (loop $init
      (i32.store (local.get $i) (i32.mul (local.get $i) (i32.const 2654435761)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $r0 (v128.load (local.get $i)))
        (local.set $r1 (v128.load (i32.add (local.get $i) (i32.const 16))))
        (local.set $r2 (v128.load (i32.add (local.get $i) (i32.const 32))))
        (local.set $r3 (v128.load (i32.add (local.get $i) (i32.const 48))))
        ;; Unpack 32-bit pairs
        (local.set $t0 (i8x16.shuffle 0 1 2 3 16 17 18 19 4 5 6 7 20 21 22 23 (local.get $r0) (local.get $r1)))
        (local.set $t1 (i8x16.shuffle 8 9 10 11 24 25 26 27 12 13 14 15 28 29 30 31 (local.get $r0) (local.get $r1)))
        (local.set $t2 (i8x16.shuffle 0 1 2 3 16 17 18 19 4 5 6 7 20 21 22 23 (local.get $r2) (local.get $r3)))
        (local.set $t3 (i8x16.shuffle 8 9 10 11 24 25 26 27 12 13 14 15 28 29 30 31 (local.get $r2) (local.get $r3)))
        ;; Unpack 64-bit halves
        (v128.store (local.get $i) (i8x16.shuffle 0 1 2 3 4 5 6 7 16 17 18 19 20 21 22 23 (local.get $t0) (local.get $t2)))
        (v128.store (i32.add (local.get $i) (i32.const 16)) (i8x16.shuffle 8 9 10 11 12 13 14 15 24 25 26 27 28 29 30 31 (local.get $t0) (local.get $t2)))
        (v128.store (i32.add (local.get $i) (i32.const 32)) (i8x16.shuffle 0 1 2 3 4 5 6 7 16 17 18 19 20 21 22 23 (local.get $t1) (local.get $t3)))
        (v128.store (i32.add (local.get $i) (i32.const 48)) (i8x16.shuffle 8 9 10 11 12 13 14 15 24 25 26 27 28 29 30 31 (local.get $t1) (local.get $t3)))
        (local.set $i (i32.add (local.get $i) (i32.const 64)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $chk (i32.xor (local.get $chk) (i32.load (i32.and (i32.mul (local.get $pass) (i32.const 68)) (i32.const 32764)))))
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 601)))
    )
    (local.get $chk)
  )
)""",
    },
    {
        "feature": "simd",
        "case": "v128-load-splat-stride",
        "name": "SIMD Splat & Lane Load/Store Gather-Scatter",
        "kind": "instruction-stress",
        "description": "Exercises v128.load32_splat, v128.load16_splat, v128.load32_lane, and v128.store32_lane over strided memory.",
        "validate_features": "simd",
        "spec_ops": ["v128.load32_splat", "v128.load16_splat", "v128.load32_lane", "v128.store32_lane"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $pass i32) (local $v v128) (local $acc v128)
    (loop $init
      (i32.store (local.get $i) (i32.add (local.get $i) (i32.const 0x1020304)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (local.set $acc (v128.const i32x4 0 0 0 0))
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $v (v128.load32_splat (local.get $i)))
        (local.set $v (v128.load32_lane 1 (i32.add (local.get $i) (i32.const 64)) (local.get $v)))
        (local.set $v (v128.load32_lane 2 (i32.add (local.get $i) (i32.const 128)) (local.get $v)))
        (local.set $v (v128.load32_lane 3 (i32.add (local.get $i) (i32.const 192)) (local.get $v)))
        (local.set $v (i32x4.add (local.get $v) (v128.load16_splat (i32.add (local.get $i) (i32.const 4)))))
        (v128.store32_lane 2 (i32.add (local.get $i) (i32.const 16384)) (local.get $v))
        (local.set $acc (i32x4.add (local.get $acc) (local.get $v)))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 16000)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 120)))
    )
    (i32.xor (i32x4.extract_lane 0 (local.get $acc)) (i32x4.extract_lane 2 (local.get $acc)))
  )
)""",
    },
    {
        "feature": "simd",
        "case": "f32x4-minmax-clamp-blur",
        "name": "SIMD f32x4 1D Box Blur & Clamped Rounding",
        "kind": "real-world-kernel",
        "description": "1D 3-tap box blur with f32x4.min, f32x4.max, f32x4.abs, and f32x4.nearest rounding over 4096 floats x 64 passes.",
        "validate_features": "simd",
        "spec_ops": ["f32x4.min", "f32x4.max", "f32x4.abs", "f32x4.nearest"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $pass i32)
    (local $v v128) (local $lo v128) (local $hi v128) (local $third v128) (local $acc v128)
    (local.set $lo (v128.const f32x4 0.0 0.0 0.0 0.0))
    (local.set $hi (v128.const f32x4 255.0 255.0 255.0 255.0))
    (local.set $third (v128.const f32x4 0.33333334 0.33333334 0.33333334 0.33333334))
    (local.set $x (i32.const 0x55aa33cc))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (f32.store (local.get $i) (f32.mul (f32.convert_i32_s (i32.shr_s (local.get $x) (i32.const 16))) (f32.const 0.02)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 16400)))
    )
    (local.set $acc (v128.const f32x4 0.0 0.0 0.0 0.0))
    (loop $outer
      (local.set $i (i32.const 4))
      (loop $inner
        (local.set $v (f32x4.mul (local.get $third)
          (f32x4.add (v128.load (i32.sub (local.get $i) (i32.const 4)))
            (f32x4.add (v128.load (local.get $i)) (v128.load (i32.add (local.get $i) (i32.const 4)))))))
        (local.set $v (f32x4.nearest (f32x4.min (local.get $hi) (f32x4.max (local.get $lo) (f32x4.abs (local.get $v))))))
        (local.set $acc (f32x4.add (local.get $acc) (local.get $v)))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 16384)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 80)))
    )
    (i32.reinterpret_f32 (f32.add (f32x4.extract_lane 0 (local.get $acc)) (f32x4.extract_lane 3 (local.get $acc))))
  )
)""",
    },
]
