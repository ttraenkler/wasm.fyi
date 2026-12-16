(module
  (memory 1)
  (data $seg "\10\20\30\40\50\60\70\80")
  (func (export "test") (result i32)
    (memory.init $seg (i32.const 64) (i32.const 2) (i32.const 4))
    (data.drop $seg)
    (i32.load (i32.const 64))
  )
)
