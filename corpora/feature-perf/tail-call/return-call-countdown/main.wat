(module
  (func $loop_rec (param $n i32) (param $acc i32) (result i32)
    (if (i32.eqz (local.get $n))
      (then (return (local.get $acc))))
    (return_call $loop_rec
      (i32.sub (local.get $n) (i32.const 1))
      (i32.xor (i32.mul (local.get $acc) (i32.const 16777619)) (local.get $n)))
  )
  (func (export "run") (result i32)
    (call $loop_rec (i32.const 150000) (i32.const 2166136261))
  )
)
