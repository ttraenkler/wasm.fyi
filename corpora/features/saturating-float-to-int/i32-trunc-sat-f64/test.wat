(module
  (func (export "test") (result i32)
    (i32.xor
      (i32.add (i32.trunc_sat_f64_u (f64.const 1e20)) (i32.trunc_sat_f64_s (f64.const -1e20)))
      (i32.add (i32.trunc_sat_f64_u (f64.const nan)) (i32.trunc_sat_f64_s (f64.const 42.9))))
  )
)
