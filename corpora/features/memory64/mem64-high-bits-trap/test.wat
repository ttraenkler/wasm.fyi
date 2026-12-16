(module
  (memory i64 1 2)
  (func (export "sanity") (result i32) (i32.const 12345))
  (func (export "test") (result i32)
    (i32.load (i64.const 0x100000000))
  )
)
