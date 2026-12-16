(module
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
)
