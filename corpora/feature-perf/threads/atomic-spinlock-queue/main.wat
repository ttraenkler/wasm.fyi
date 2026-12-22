(module
  (memory 1 1 shared)
  ;; addr 0: lock, addr 4: head, addr 8: tail, addr 64..1088: 256-entry ring
  (func $lock
    (loop $spin
      (br_if $spin (i32.atomic.rmw.xchg (i32.const 0) (i32.const 1)))
    )
  )
  (func $unlock
    (i32.atomic.store (i32.const 0) (i32.const 0))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $idx i32) (local $val i32) (local $acc i32)
    (i32.atomic.store (i32.const 0) (i32.const 0))
    (i32.atomic.store (i32.const 4) (i32.const 0))
    (i32.atomic.store (i32.const 8) (i32.const 0))
    (loop $L
      ;; Push
      (call $lock)
      (local.set $idx (i32.and (i32.load (i32.const 8)) (i32.const 255)))
      (i32.store (i32.add (i32.const 64) (i32.shl (local.get $idx) (i32.const 2))) (i32.mul (local.get $i) (i32.const 2654435761)))
      (i32.store (i32.const 8) (i32.add (i32.load (i32.const 8)) (i32.const 1)))
      (call $unlock)
      ;; Pop
      (call $lock)
      (local.set $idx (i32.and (i32.load (i32.const 4)) (i32.const 255)))
      (local.set $val (i32.load (i32.add (i32.const 64) (i32.shl (local.get $idx) (i32.const 2)))))
      (i32.store (i32.const 4) (i32.add (i32.load (i32.const 4)) (i32.const 1)))
      (call $unlock)
      (local.set $acc (i32.xor (i32.rotl (local.get $acc) (i32.const 1)) (local.get $val)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 120000)))
    )
    (local.get $acc)
  )
)
