(module
  (global $g32 (export "g32") (mut i32) (i32.const 10))
  (global $g64 (export "g64") (mut i64) (i64.const 20))
  (func (export "test") (result i32)
    (global.set $g32 (i32.add (global.get $g32) (i32.const 32)))
    (global.set $g64 (i64.add (global.get $g64) (i64.const 80)))
    (i32.add (global.get $g32) (i32.wrap_i64 (global.get $g64)))
  )
)
