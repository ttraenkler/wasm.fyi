(module
  (func (export "test") (result i32)
    (local $x externref)
    (local $a anyref)
    (local.set $x (extern.convert_any (ref.i31 (i32.const 88))))
    (local.set $a (any.convert_extern (local.get $x)))
    (i31.get_s (ref.cast (ref i31) (local.get $a)))
  )
)
