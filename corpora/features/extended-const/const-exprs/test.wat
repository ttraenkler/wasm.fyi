(module
  (memory 1)
  (table 16 funcref)
  (global $base i32 (i32.add (i32.mul (i32.const 4) (i32.const 16)) (i32.sub (i32.const 10) (i32.const 2))))
  (global $g64 i64 (i64.add (i64.mul (i64.const 1000) (i64.const 25)) (i64.sub (i64.const 50) (i64.const 8))))
  (data (i32.add (global.get $base) (i32.const 8)) "\2a\00\00\00")
  (elem (i32.sub (i32.mul (i32.const 2) (i32.const 3)) (i32.const 1)) $f)
  (func $f (result i32) (i32.const 99))
  (func (export "test") (result i32)
    (i32.add
      (i32.add (i32.load (i32.const 80)) (i32.wrap_i64 (global.get $g64)))
      (call_indirect (result i32) (i32.const 5)))
  )
)
