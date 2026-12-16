(module
  (memory 1)
  (data (i32.add (i32.const 64) (i32.mul (i32.const 4) (i32.const 4))) "\2a\00\00\00")
  (func (export "test") (result i32)
    (i32.load (i32.const 80))
  )
)
