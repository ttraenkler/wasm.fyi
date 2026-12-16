(module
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
)
