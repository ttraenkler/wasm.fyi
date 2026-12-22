(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $w i32) (local $s0 i32) (local $s1 i32) (local $sum i32) (local $pass i32)
    ;; Synthesize 16384 bytes (4096 packed words) of audio data
    (local.set $x (i32.const 0x517cc1b7))
    (loop $fill
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (i32.store (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $fill (i32.lt_u (local.get $i) (i32.const 16384)))
    )
    ;; Mix 32 passes over 4096 packed stereo frames
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $w (i32.load (local.get $i)))
        ;; Two signed 16-bit samples + two signed 8-bit sideband deltas
        (local.set $s0 (i32.add (i32.mul (i32.extend16_s (local.get $w)) (i32.const 3))
                                (i32.extend8_s (i32.shr_u (local.get $w) (i32.const 8)))))
        (local.set $s1 (i32.add (i32.mul (i32.extend16_s (i32.shr_u (local.get $w) (i32.const 16))) (i32.const 5))
                                (i32.extend8_s (i32.shr_u (local.get $w) (i32.const 24)))))
        (local.set $sum (i32.add (local.get $sum) (i32.shr_s (i32.add (local.get $s0) (local.get $s1)) (i32.const 3))))
        (local.set $i (i32.add (local.get $i) (i32.const 4)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 16384)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 48)))
    )
    (local.get $sum)
  )
)
