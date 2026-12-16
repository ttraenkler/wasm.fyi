(module
  (memory 1)
  (func (export "test") (result i32)
    (memory.fill (i32.const 16) (i32.const 0x5a) (i32.const 32))
    (i32.add (i32.load (i32.const 16)) (i32.load8_u (i32.const 47)))
  )
)
