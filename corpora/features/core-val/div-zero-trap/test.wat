(module
  (func (export "sanity") (result i32) (i32.const 12345))
  (func (export "test") (result i32)
    (i32.div_s (i32.const 42) (i32.const 0))
  )
)
