(module
  (func (export "test") (result i32)
    (local $v v128) (local $acc i32)
    (local.set $v (i8x16.relaxed_swizzle
      (v128.const i8x16 10 20 30 40 50 60 70 80 90 100 110 120 1 2 3 4)
      (v128.const i8x16 3 2 1 0 7 6 5 4 11 10 9 8 15 14 13 12)))
    (local.set $acc (i8x16.extract_lane_u 0 (local.get $v)))
    (local.set $v (i32x4.relaxed_laneselect (v128.const i32x4 11 22 33 44) (v128.const i32x4 55 66 77 88) (v128.const i32x4 -1 0 -1 0)))
    (i32.add (local.get $acc) (i32.add (i32x4.extract_lane 0 (local.get $v)) (i32x4.extract_lane 1 (local.get $v))))
  )
)
