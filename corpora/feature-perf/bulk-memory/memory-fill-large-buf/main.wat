(module
  (memory 4)
  (func (export "run") (result i32)
    (local $i i32) (local $chk i32)
    (loop $L
      (memory.fill (i32.const 0) (i32.xor (local.get $i) (i32.const 0xa5)) (i32.const 131072))
      (local.set $chk (i32.add (i32.rotl (local.get $chk) (i32.const 1)) (i32.load (i32.and (i32.mul (local.get $i) (i32.const 4093)) (i32.const 131068)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 160)))
    )
    (local.get $chk)
  )
)
