(module
  (global $gf32 (export "gf32") (mut f32) (f32.const 3.5))
  (global $gf64 (export "gf64") (mut f64) (f64.const 4.5))
  (func (export "test") (result i32)
    (global.set $gf32 (f32.mul (global.get $gf32) (f32.const 2.0)))
    (global.set $gf64 (f64.mul (global.get $gf64) (f64.const 2.0)))
    (i32.add (i32.trunc_f32_s (global.get $gf32)) (i32.trunc_f64_s (global.get $gf64)))
  )
)
