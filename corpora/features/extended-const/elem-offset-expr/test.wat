(module
  (table 16 funcref)
  (elem (i32.sub (i32.mul (i32.const 2) (i32.const 3)) (i32.const 1)) $f)
  (func $f (result i32) (i32.const 99))
  (func (export "test") (result i32)
    (call_indirect (result i32) (i32.const 5))
  )
)
