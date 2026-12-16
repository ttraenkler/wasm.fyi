(module
  (func (export "test") (result i32)
    (local $lo i64) (local $hi i64)
    (i64.sub128 (i64.const 0) (i64.const 5) (i64.const 1) (i64.const 2))
    (local.set $hi) (local.set $lo)
    (i32.xor (i32.wrap_i64 (local.get $lo)) (i32.wrap_i64 (local.get $hi)))
  )
)
