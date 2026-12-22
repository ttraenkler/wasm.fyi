(module
  (table $t 64 funcref)
  (elem declare func $h0 $h1)
  (func $h0 (param i32) (result i32) (i32.add (local.get 0) (i32.const 1)))
  (func $h1 (param i32) (result i32) (i32.add (local.get 0) (i32.const 2)))

  (func (export "run") (result i32)
    (local $i i32) (local $idx i32) (local $r funcref) (local $cnt i32)
    (table.fill $t (i32.const 0) (ref.null func) (i32.const 64))
    (loop $L
      (local.set $idx (i32.and (local.get $i) (i32.const 63)))
      (local.set $r (table.get $t (local.get $idx)))
      (if (ref.is_null (local.get $r))
        (then
          (table.set $t (local.get $idx) (select (result funcref) (ref.func $h0) (ref.func $h1) (i32.and (local.get $i) (i32.const 1))))
          (local.set $cnt (i32.add (local.get $cnt) (i32.const 1))))
        (else
          (table.set $t (i32.and (i32.add (local.get $idx) (i32.const 7)) (i32.const 63)) (local.get $r))
          (table.set $t (local.get $idx) (ref.null func))
          (local.set $cnt (i32.xor (local.get $cnt) (local.get $idx)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 40000)))
    )
    (local.get $cnt)
  )
)
