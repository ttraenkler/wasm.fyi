(module
  (memory 2)
  (func (export "run") (result i32)
    (local $i i32) (local $pass i32) (local $x i32)
    (local $c0 v128) (local $c1 v128) (local $c2 v128) (local $c3 v128)
    (local $v v128) (local $out v128) (local $acc v128)
    ;; Matrix columns
    (local.set $c0 (v128.const f32x4 0.99 0.01 -0.02 0.005))
    (local.set $c1 (v128.const f32x4 -0.01 0.98 0.015 0.002))
    (local.set $c2 (v128.const f32x4 0.02 -0.015 0.97 0.003))
    (local.set $c3 (v128.const f32x4 0.001 0.002 0.003 1.0))
    ;; 2048 vec4s = 32768 bytes
    (local.set $x (i32.const 0x31415926))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (f32.store (local.get $i) (f32.mul (f32.convert_i32_s (i32.shr_s (local.get $x) (i32.const 18))) (f32.const 0.001)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (local.set $acc (v128.const f32x4 0.0 0.0 0.0 0.0))
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $v (v128.load (local.get $i)))
        (local.set $out
          (f32x4.add
            (f32x4.add
              (f32x4.mul (local.get $c0) (f32x4.splat (f32x4.extract_lane 0 (local.get $v))))
              (f32x4.mul (local.get $c1) (f32x4.splat (f32x4.extract_lane 1 (local.get $v)))))
            (f32x4.add
              (f32x4.mul (local.get $c2) (f32x4.splat (f32x4.extract_lane 2 (local.get $v))))
              (f32x4.mul (local.get $c3) (f32x4.splat (f32x4.extract_lane 3 (local.get $v)))))))
        (v128.store (i32.add (local.get $i) (i32.const 32768)) (local.get $out))
        (local.set $acc (f32x4.add (local.get $acc) (local.get $out)))
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 48)))
    )
    (i32.xor
      (i32.reinterpret_f32 (f32x4.extract_lane 0 (local.get $acc)))
      (i32.reinterpret_f32 (f32x4.extract_lane 3 (local.get $acc))))
  )
)
