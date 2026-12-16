(module
  (rec
    (type $base (sub (struct (field i32))))
    (type $sub1 (sub final $base (struct (field i32) (field i32))))
    (type $sub2 (sub final $base (struct (field i32) (field i64))))
  )
  (func (export "sanity") (result i32) (i32.const 12345))
  (func (export "test") (result i32)
    (local $x anyref)
    (local.set $x (struct.new $sub2 (i32.const 1) (i64.const 2)))
    (struct.get $sub1 1 (ref.cast (ref $sub1) (local.get $x)))
  )
)
