(module
  (func (export "test") (result i32)
    (local $x i64)
    (local.set $x (i64.xor (i64.trunc_sat_f64_s (f64.const -inf)) (i64.trunc_sat_f64_u (f64.const -1.0))))
    (local.set $x (i64.add (local.get $x) (i64.trunc_sat_f64_u (f64.const 1000.7))))
    (i32.xor (i32.wrap_i64 (local.get $x)) (i32.wrap_i64 (i64.shr_u (local.get $x) (i64.const 32))))
  )
)
