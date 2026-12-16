(module
  (memory i64 1 4)
  (data (i64.const 16) "\2a\00\00\00")
  (func (export "test") (result i32)
    (local $old i64)
    (local.set $old (memory.grow (i64.const 1)))
    (i32.store (i64.const 65544) (i32.const 200))
    (i32.add
      (i32.load (i64.const 16))
      (i32.add (i32.wrap_i64 (local.get $old))
        (i32.add (i32.wrap_i64 (memory.size)) (i32.load (i64.const 65544)))))
  )
)
