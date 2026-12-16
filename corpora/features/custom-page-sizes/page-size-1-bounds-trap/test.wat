(module
  (memory 64 64 (pagesize 1))
  (func (export "sanity") (result i32) (i32.const 12345))
  (func (export "test") (result i32)
    (i32.load8_u (i32.const 64))
  )
)
