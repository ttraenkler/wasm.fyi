(module
  (func (export "test") (result i32)
    (local $v v128)
    (local.set $v (i16x8.relaxed_q15mulr_s (v128.const i16x8 16384 -16384 8192 24576 1000 -2000 3000 4000) (v128.const i16x8 16384 16384 16384 8192 16384 16384 8192 8192)))
    (i32.add (i16x8.extract_lane_s 0 (local.get $v)) (i16x8.extract_lane_s 3 (local.get $v)))
  )
)
