(module
  (table $t0 2 funcref)
  (table $t1 4 externref)
  (func (export "test") (result i32)
    (table.fill $t1 (i32.const 0) (ref.null extern) (i32.const 4))
    (i32.add (table.size $t1) (ref.is_null (table.get $t1 (i32.const 3))))
  )
)
