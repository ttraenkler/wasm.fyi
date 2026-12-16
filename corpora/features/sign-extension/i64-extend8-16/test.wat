(module
  (func (export "test") (result i32)
    (local $b i64)
    (local.set $b (i64.add (i64.extend8_s (i64.const 0xff)) (i64.extend16_s (i64.const 0xfffe))))
    (i32.xor (i32.wrap_i64 (local.get $b)) (i32.wrap_i64 (i64.shr_u (local.get $b) (i64.const 32))))
  )
)
