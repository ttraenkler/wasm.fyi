(module
  (func (export "test") (result i32)
    (i32.xor
      (i32.add (i32.trunc_sat_f32_s (f32.const nan)) (i32.trunc_sat_f32_s (f32.const inf)))
      (i32.add (i32.trunc_sat_f32_s (f32.const -inf)) (i32.trunc_sat_f32_u (f32.const -5.0))))
  )
)
