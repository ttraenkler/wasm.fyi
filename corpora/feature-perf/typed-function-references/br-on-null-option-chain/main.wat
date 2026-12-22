(module
  (type $fn (func (param i32) (result i32)))
  (table $t 8 (ref null $fn))
  (elem (i32.const 0) (ref null $fn) (ref.func $f0) (ref.null $fn) (ref.func $f1) (ref.null $fn) (ref.func $f2) (ref.func $f0) (ref.null $fn) (ref.func $f1))
  (func $f0 (type $fn) (i32.add (local.get 0) (i32.const 11)))
  (func $f1 (type $fn) (i32.xor (local.get 0) (i32.const 0x3333)))
  (func $f2 (type $fn) (i32.rotl (local.get 0) (i32.const 5)))

  (func (export "run") (result i32)
    (local $i i32) (local $acc i32) (local $f (ref $fn))
    (local.set $acc (i32.const 99))
    (loop $L
      (block $was_null
        (local.set $f (br_on_null $was_null (table.get $t (i32.and (local.get $i) (i32.const 7)))))
        (local.set $acc (call_ref $fn (local.get $acc) (local.get $f)))
      )
      (local.set $acc (i32.add (local.get $acc) (i32.const 1)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 150000)))
    )
    (local.get $acc)
  )
)
