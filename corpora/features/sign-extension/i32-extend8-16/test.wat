(module
  (func (export "test") (result i32)
    (i32.add
      (i32.add (i32.extend8_s (i32.const 0x80)) (i32.extend8_s (i32.const 0x7f)))
      (i32.add (i32.extend16_s (i32.const 0x8000)) (i32.extend16_s (i32.const 0x7fff))))
  )
)
