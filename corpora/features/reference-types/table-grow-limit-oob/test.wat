(module
  (table $t 2 4 funcref)
  (func (export "test") (result i32)
    (local $r1 i32) (local $r2 i32)
    (local.set $r1 (table.grow $t (ref.null func) (i32.const 2)))
    (local.set $r2 (table.grow $t (ref.null func) (i32.const 1)))
    (i32.add (i32.mul (local.get $r1) (i32.const 100)) (i32.add (i32.mul (table.size $t) (i32.const 10)) (i32.eq (local.get $r2) (i32.const -1))))
  )
)
