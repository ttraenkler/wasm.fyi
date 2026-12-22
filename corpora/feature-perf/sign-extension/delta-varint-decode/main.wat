(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $x i64) (local $cur i64) (local $chk i64) (local $pass i32) (local $w i64)
    (local.set $x (i64.const 0x243f6a8885a308d3))
    (loop $fill
      (local.set $x (i64.add (i64.mul (local.get $x) (i64.const 6364136223846793005)) (i64.const 1)))
      (i64.store (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 8)))
      (br_if $fill (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $w (i64.load (local.get $i)))
        ;; Each 64-bit packet carries 1x i8 delta + 1x i16 delta + 1x i32 delta
        (local.set $cur (i64.add (local.get $cur) (i64.extend8_s (local.get $w))))
        (local.set $cur (i64.add (local.get $cur) (i64.extend16_s (i64.shr_u (local.get $w) (i64.const 8)))))
        (local.set $cur (i64.add (local.get $cur) (i64.extend32_s (i64.shr_u (local.get $w) (i64.const 24)))))
        (local.set $chk (i64.xor (i64.rotl (local.get $chk) (i64.const 5)) (local.get $cur)))
        (local.set $i (i32.add (local.get $i) (i32.const 8)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 40)))
    )
    (i32.xor (i32.wrap_i64 (local.get $chk)) (i32.wrap_i64 (i64.shr_u (local.get $chk) (i64.const 32))))
  )
)
