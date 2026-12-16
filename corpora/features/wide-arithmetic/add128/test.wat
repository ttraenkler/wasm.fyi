(module
  (func (export "test") (result i32)
    (local $lo i64) (local $hi i64)
    (i64.add128 (i64.const -1) (i64.const 1) (i64.const 2) (i64.const 3))
    (local.set $hi) (local.set $lo)
    (i32.add (i32.wrap_i64 (local.get $lo)) (i32.mul (i32.wrap_i64 (local.get $hi)) (i32.const 100)))
  )
)
