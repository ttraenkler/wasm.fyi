(module
  (global $g0 (export "g0") (mut i32) (i32.const 0))
  (global $g1 (export "g1") (mut i32) (i32.const 0))
  (global $g2 (export "g2") (mut i64) (i64.const 0))
  (global $g3 (export "g3") (mut i64) (i64.const 0))

  (func $step (param $k i32)
    (global.set $g0 (i32.xor (i32.add (global.get $g0) (local.get $k)) (i32.rotl (global.get $g1) (i32.const 5))))
    (global.set $g1 (i32.add (global.get $g1) (i32.mul (global.get $g0) (i32.const 1664525))))
    (global.set $g2 (i64.add (global.get $g2) (i64.extend_i32_u (global.get $g0))))
    (global.set $g3 (i64.xor (global.get $g3) (i64.rotl (global.get $g2) (i64.const 13))))
  )

  (func (export "run") (result i32)
    (local $i i32)
    (global.set $g0 (i32.const 0x12345678))
    (global.set $g1 (i32.const 0x9e3779b9))
    (global.set $g2 (i64.const 0x0123456789abcdef))
    (global.set $g3 (i64.const 0xfedcba9876543210))
    (loop $L
      (call $step (local.get $i))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 200000)))
    )
    (i32.xor
      (i32.xor (global.get $g0) (global.get $g1))
      (i32.xor (i32.wrap_i64 (global.get $g2)) (i32.wrap_i64 (i64.shr_u (global.get $g3) (i64.const 32)))))
  )
)
