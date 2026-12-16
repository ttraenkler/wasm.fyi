(module
  (memory 64 80 (pagesize 1))
  (func (export "test") (result i32)
    (local $r1 i32) (local $r2 i32)
    (local.set $r1 (memory.grow (i32.const 16)))
    (local.set $r2 (memory.grow (i32.const 1)))
    (i32.add (i32.mul (local.get $r1) (i32.const 1000)) (i32.add (i32.mul (memory.size) (i32.const 10)) (i32.eq (local.get $r2) (i32.const -1))))
  )
)
