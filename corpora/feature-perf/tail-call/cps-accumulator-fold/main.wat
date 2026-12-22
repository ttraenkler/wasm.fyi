(module
  (func $step (param $n i32) (param $a i32) (param $b i32) (param $c i32) (param $d i32) (param $e i32) (param $f i32) (param $g i32) (result i32)
    (if (i32.eqz (local.get $n))
      (then
        (return (i32.xor (i32.add (local.get $a) (local.get $b))
                  (i32.xor (i32.add (local.get $c) (local.get $d))
                    (i32.xor (i32.add (local.get $e) (local.get $f)) (local.get $g)))))))
    ;; Permute all 7 state lanes in the tail call
    (return_call $step
      (i32.sub (local.get $n) (i32.const 1))
      (i32.add (local.get $b) (local.get $g))
      (i32.xor (local.get $c) (local.get $a))
      (i32.rotl (local.get $d) (i32.const 3))
      (i32.add (local.get $e) (local.get $n))
      (i32.xor (local.get $f) (local.get $b))
      (i32.sub (local.get $g) (local.get $c))
      (i32.add (local.get $a) (i32.const 17)))
  )
  (func (export "run") (result i32)
    (call $step (i32.const 500000) (i32.const 1) (i32.const 2) (i32.const 3) (i32.const 4) (i32.const 5) (i32.const 6) (i32.const 7))
  )
)
