(module
  (global $g32 i32 (i32.add (i32.mul (i32.const 4) (i32.const 16)) (i32.sub (i32.const 10) (i32.const 2))))
  (global $g64 i64 (i64.add (i64.mul (i64.const 1000) (i64.const 25)) (i64.sub (i64.const 50) (i64.const 8))))
  (func (export "test") (result i32)
    (i32.add (global.get $g32) (i32.wrap_i64 (global.get $g64)))
  )
)
