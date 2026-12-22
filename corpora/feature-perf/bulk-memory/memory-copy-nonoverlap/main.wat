(module
  (memory 4)
  (func (export "run") (result i32)
    (local $i i32) (local $chk i32)
    ;; Seed first 64 KiB
    (loop $init
      (i32.store (local.get $i) (i32.mul (local.get $i) (i32.const 2654435761)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 65536)))
    )
    (local.set $i (i32.const 0))
    (loop $L
      (memory.copy (i32.const 65536) (i32.const 0) (i32.const 65536))
      (i32.store (i32.const 65536) (i32.add (i32.load (i32.const 65536)) (local.get $i)))
      (memory.copy (i32.const 0) (i32.const 65536) (i32.const 65536))
      (local.set $chk (i32.xor (local.get $chk) (i32.load (i32.and (i32.mul (local.get $i) (i32.const 1021)) (i32.const 65532)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 120)))
    )
    (local.get $chk)
  )
)
