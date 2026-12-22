(module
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
)
