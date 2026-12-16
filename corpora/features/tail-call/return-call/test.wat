(module
  (func $sum_tail (param $n i32) (param $acc i32) (result i32)
    (if (i32.eqz (local.get $n)) (then (return (local.get $acc))))
    (return_call $sum_tail (i32.sub (local.get $n) (i32.const 1)) (i32.add (local.get $acc) (i32.and (local.get $n) (i32.const 7))))
  )
  (func (export "test") (result i32)
    (call $sum_tail (i32.const 200000) (i32.const 0))
  )
)
