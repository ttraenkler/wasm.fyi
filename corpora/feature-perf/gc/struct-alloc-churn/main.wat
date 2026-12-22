(module
  (type $pt (struct (field i32) (field i32) (field i32) (field i32)))
  (func (export "run") (result i32)
    (local $i i32) (local $acc i32) (local $p (ref $pt))
    (loop $L
      (local.set $p (struct.new $pt
        (local.get $i)
        (i32.add (local.get $i) (local.get $acc))
        (i32.xor (local.get $i) (i32.const 0x5a5a))
        (i32.mul (local.get $i) (i32.const 3))))
      (local.set $acc (i32.xor (local.get $acc)
        (i32.add (struct.get $pt 1 (local.get $p)) (struct.get $pt 3 (local.get $p)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 350000)))
    )
    (local.get $acc)
  )
)
