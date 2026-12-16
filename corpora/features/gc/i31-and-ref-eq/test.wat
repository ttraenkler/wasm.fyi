(module
  (type $box (struct (field i32)))
  (func (export "test") (result i32)
    (local $a eqref) (local $b eqref) (local $i (ref i31))
    (local.set $a (struct.new $box (i32.const 1)))
    (local.set $b (struct.new $box (i32.const 1)))
    (local.set $i (ref.i31 (i32.const -7)))
    (i32.add
      (i32.add (i32.mul (ref.eq (local.get $a) (local.get $a)) (i32.const 100))
               (i32.mul (i32.eqz (ref.eq (local.get $a) (local.get $b))) (i32.const 10)))
      (i32.add (i31.get_s (local.get $i)) (i32.and (i31.get_u (local.get $i)) (i32.const 0xff))))
  )
)
