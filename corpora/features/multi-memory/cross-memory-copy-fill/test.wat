(module
  (memory $m0 1)
  (memory $m1 1)
  (func (export "test") (result i32)
    (memory.fill $m1 (i32.const 16) (i32.const 0x07) (i32.const 8))
    (memory.copy $m0 $m1 (i32.const 32) (i32.const 16) (i32.const 8))
    (i32.add (i32.load8_u $m0 (i32.const 32)) (i32.load8_u $m0 (i32.const 39)))
  )
)
