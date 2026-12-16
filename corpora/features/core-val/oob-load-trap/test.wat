(module
  (memory 1)
  (func (export "sanity") (result i32) (i32.const 12345))
  (func (export "test") (result i32)
    (i32.load (i32.const 65536))
  )
)
