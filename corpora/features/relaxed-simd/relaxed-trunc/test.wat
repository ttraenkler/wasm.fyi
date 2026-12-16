(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128) (local $c v128)
    (local.set $a (i32x4.relaxed_trunc_f32x4_s (v128.const f32x4 10.0 -20.0 30.0 40.0)))
    (local.set $b (i32x4.relaxed_trunc_f32x4_u (v128.const f32x4 5.0 6.0 7.0 8.0)))
    (local.set $c (i32x4.relaxed_trunc_f64x2_s_zero (v128.const f64x2 14.0 25.0)))
    (i32.add
      (i32.add (i32x4.extract_lane 1 (local.get $a)) (i32x4.extract_lane 2 (local.get $b)))
      (i32x4.extract_lane 0 (local.get $c)))
  )
)
