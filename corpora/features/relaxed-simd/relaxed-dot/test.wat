(module
  (func (export "test") (result i32)
    (local $a v128) (local $b v128)
    (local.set $a (i16x8.relaxed_dot_i8x16_i7x16_s (i8x16.splat (i32.const 3)) (i8x16.splat (i32.const 4))))
    (local.set $b (i32x4.relaxed_dot_i8x16_i7x16_add_s (i8x16.splat (i32.const 2)) (i8x16.splat (i32.const 5)) (i32x4.splat (i32.const 10))))
    (i32.add (i16x8.extract_lane_s 0 (local.get $a)) (i32x4.extract_lane 0 (local.get $b)))
  )
)
