(module
  (memory $m0 1 2)
  (memory $m1 1 4)
  (func (export "test") (result i32)
    (local $old i32)
    (local.set $old (memory.grow $m1 (i32.const 2)))
    (i32.store $m1 (i32.const 65540) (i32.const 77))
    (i32.add
      (i32.add (memory.size $m0) (i32.mul (local.get $old) (i32.const 10)))
      (i32.add (memory.size $m1) (i32.load $m1 (i32.const 65540))))
  )
)
