(module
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
)
