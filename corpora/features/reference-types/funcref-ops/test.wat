(module
  (elem declare func $f1 $f2)
  (func $f1 (result i32) (i32.const 11))
  (func $f2 (result i32) (i32.const 22))
  (func (export "test") (result i32)
    (local $r funcref)
    (local.set $r (select (result funcref) (ref.func $f1) (ref.null func) (i32.const 1)))
    (i32.add
      (i32.mul (ref.is_null (ref.null func)) (i32.const 10))
      (i32.eqz (ref.is_null (local.get $r))))
  )
)
