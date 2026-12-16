(module
  (memory 1 2 shared)
  (func (export "test") (result i32)
    (local $acc i32)
    (i32.atomic.store (i32.const 0) (i32.const 42))
    ;; Miss: expected 1 != 42 -> leaves 42 untouched
    (local.set $acc (i32.atomic.rmw.cmpxchg (i32.const 0) (i32.const 1) (i32.const 777)))
    ;; Hit: expected 42 == 42 -> stores 99
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.cmpxchg (i32.const 0) (i32.const 42) (i32.const 99))))
    (i32.atomic.store8 (i32.const 16) (i32.const 7))
    (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw8.add_u (i32.const 16) (i32.const 3))))
    (i32.add (local.get $acc) (i32.atomic.load (i32.const 0)))
  )
)
