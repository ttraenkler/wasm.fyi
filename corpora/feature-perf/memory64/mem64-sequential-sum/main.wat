(module
  (memory i64 4)
  (func (export "run") (result i32)
    (local $p i64) (local $pass i32) (local $acc i64)
    (loop $init
      (i64.store (local.get $p) (i64.mul (i64.add (local.get $p) (i64.const 1)) (i64.const 6364136223846793005)))
      (local.set $p (i64.add (local.get $p) (i64.const 8)))
      (br_if $init (i64.lt_u (local.get $p) (i64.const 262144)))
    )
    (loop $outer
      (local.set $p (i64.const 0))
      (loop $inner
        (local.set $acc (i64.xor (i64.rotl (local.get $acc) (i64.const 1)) (i64.load (local.get $p))))
        (local.set $p (i64.add (local.get $p) (i64.const 8)))
        (br_if $inner (i64.lt_u (local.get $p) (i64.const 262144)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 17)))
    )
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)
