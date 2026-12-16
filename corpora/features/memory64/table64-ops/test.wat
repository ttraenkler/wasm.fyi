(module
  (type $fn (func (result i32)))
  (table i64 2 funcref)
  (elem (i64.const 0) $f1 $f2)
  (func $f1 (type $fn) (i32.const 13))
  (func $f2 (type $fn) (i32.const 29))
  (func (export "test") (result i32)
    (local $old i64)
    (local.set $old (table.grow (ref.func $f2) (i64.const 2)))
    (i32.add
      (i32.add (call_indirect (type $fn) (i64.const 0)) (call_indirect (type $fn) (i64.const 3)))
      (i32.wrap_i64 (i64.add (local.get $old) (table.size))))
  )
)
