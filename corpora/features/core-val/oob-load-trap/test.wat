(module
  (memory 1)
  (func (export "test") (result i32)
    (i32.load (i32.const 65536))
  )
)
