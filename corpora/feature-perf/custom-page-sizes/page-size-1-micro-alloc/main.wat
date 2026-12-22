(module
  (memory 1024 65536 (pagesize 1))
  (func (export "run") (result i32)
    (local $i i32) (local $pass i32) (local $sz i32) (local $acc i32)
    ;; Grow up to 16384 bytes (idempotent on subsequent runs)
    (loop $grow
      (if (i32.lt_u (memory.size) (i32.const 16384))
        (then
          (drop (memory.grow (i32.const 256)))
          (br $grow)))
    )
    (local.set $sz (memory.size))
    (loop $init
      (i32.store (local.get $i) (i32.mul (local.get $i) (i32.const 2654435761)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (local.get $sz)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $acc (i32.xor (i32.rotl (local.get $acc) (i32.const 1)) (i32.load (local.get $i))))
        (local.set $i (i32.add (local.get $i) (i32.const 4)))
        (br_if $inner (i32.lt_u (local.get $i) (local.get $sz)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 48)))
    )
    (i32.xor (local.get $acc) (local.get $sz))
  )
)
