(module
  (memory i64 1)
  (func (export "test") (result i32)
    (memory.fill (i64.const 64) (i32.const 0x05) (i64.const 16))
    (memory.copy (i64.const 96) (i64.const 64) (i64.const 16))
    (i32.add (i32.load8_u (i64.const 96)) (i32.load8_u (i64.const 111)))
  )
)
