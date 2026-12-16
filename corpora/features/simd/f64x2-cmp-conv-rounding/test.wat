(module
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
)
