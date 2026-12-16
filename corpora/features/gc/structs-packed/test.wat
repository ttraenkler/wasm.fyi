(module
  (type $pt (struct (field $x (mut i32)) (field $tag i8) (field $half i16)))
  (func (export "test") (result i32)
    (local $p (ref $pt)) (local $z (ref $pt))
    (local.set $p (struct.new $pt (i32.const 10) (i32.const -5) (i32.const 300)))
    (local.set $z (struct.new_default $pt))
    (struct.set $pt $x (local.get $p) (i32.add (struct.get $pt $x (local.get $p)) (i32.const 32)))
    (i32.add
      (i32.add (struct.get $pt $x (local.get $p)) (struct.get_s $pt $tag (local.get $p)))
      (i32.add (struct.get_u $pt $half (local.get $p)) (struct.get $pt $x (local.get $z))))
  )
)
