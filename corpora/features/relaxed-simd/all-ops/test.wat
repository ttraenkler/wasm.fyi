(module
  (func (export "test") (result i32)
    (local $v v128) (local $acc i32)
    ;; relaxed_swizzle with in-range indices 0..15 (deterministic across x86 & ARM64)
    (local.set $v (i8x16.relaxed_swizzle
      (v128.const i8x16 10 20 30 40 50 60 70 80 90 100 110 120 1 2 3 4)
      (v128.const i8x16 3 2 1 0 7 6 5 4 11 10 9 8 15 14 13 12)))
    (local.set $acc (i8x16.extract_lane_u 0 (local.get $v)))
    ;; relaxed_trunc with exact in-range integers
    (local.set $v (i32x4.relaxed_trunc_f32x4_s (v128.const f32x4 10.0 -20.0 30.0 40.0)))
    (local.set $acc (i32.add (local.get $acc) (i32x4.extract_lane 1 (local.get $v))))
    ;; f32x4 / f64x2 relaxed_madd / nmadd with exact binary floats
    (local.set $v (f32x4.relaxed_madd (v128.const f32x4 2.0 3.0 4.0 5.0) (v128.const f32x4 4.0 5.0 6.0 7.0) (v128.const f32x4 1.0 1.0 1.0 1.0)))
    (local.set $v (f32x4.relaxed_nmadd (v128.const f32x4 1.0 1.0 1.0 1.0) (v128.const f32x4 2.0 2.0 2.0 2.0) (local.get $v)))
    (local.set $acc (i32.add (local.get $acc) (i32x4.extract_lane 0 (i32x4.relaxed_trunc_f32x4_u (local.get $v)))))
    (local.set $v (f64x2.relaxed_madd (v128.const f64x2 3.0 5.0) (v128.const f64x2 4.0 6.0) (v128.const f64x2 2.0 2.0)))
    (local.set $acc (i32.add (local.get $acc) (i32x4.extract_lane 0 (i32x4.relaxed_trunc_f64x2_s_zero (local.get $v)))))
    ;; relaxed_laneselect with canonical all-0 / all-1 masks
    (local.set $v (i32x4.relaxed_laneselect (v128.const i32x4 11 22 33 44) (v128.const i32x4 55 66 77 88) (v128.const i32x4 -1 0 -1 0)))
    (local.set $acc (i32.add (local.get $acc) (i32.add (i32x4.extract_lane 0 (local.get $v)) (i32x4.extract_lane 1 (local.get $v)))))
    ;; relaxed_min / max with distinct non-NaN non-zero floats
    (local.set $v (f32x4.relaxed_min (v128.const f32x4 5.0 2.0 8.0 1.0) (v128.const f32x4 3.0 4.0 6.0 9.0)))
    (local.set $acc (i32.add (local.get $acc) (i32x4.extract_lane 0 (i32x4.relaxed_trunc_f32x4_s (local.get $v)))))
    ;; relaxed_dot & dot_add with non-negative i7 inputs (0..127)
    (local.set $v (i16x8.relaxed_dot_i8x16_i7x16_s (i8x16.splat (i32.const 3)) (i8x16.splat (i32.const 4))))
    (local.set $acc (i32.add (local.get $acc) (i16x8.extract_lane_s 0 (local.get $v))))
    (local.set $v (i32x4.relaxed_dot_i8x16_i7x16_add_s (i8x16.splat (i32.const 2)) (i8x16.splat (i32.const 5)) (i32x4.splat (i32.const 10))))
    (i32.add (local.get $acc) (i32x4.extract_lane 0 (local.get $v)))
  )
)
