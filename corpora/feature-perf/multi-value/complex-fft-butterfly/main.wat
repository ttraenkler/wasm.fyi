(module
  (func $cmul (param $ar f64) (param $ai f64) (param $br f64) (param $bi f64) (result f64 f64)
    (f64.sub (f64.mul (local.get $ar) (local.get $br)) (f64.mul (local.get $ai) (local.get $bi)))
    (f64.add (f64.mul (local.get $ar) (local.get $bi)) (f64.mul (local.get $ai) (local.get $br)))
  )
  (func $butterfly (param $ur f64) (param $ui f64) (param $vr f64) (param $vi f64) (param $wr f64) (param $wi f64) (result f64 f64 f64 f64)
    (local $tr f64) (local $ti f64)
    (call $cmul (local.get $vr) (local.get $vi) (local.get $wr) (local.get $wi))
    (local.set $ti) (local.set $tr)
    (f64.add (local.get $ur) (local.get $tr))
    (f64.add (local.get $ui) (local.get $ti))
    (f64.sub (local.get $ur) (local.get $tr))
    (f64.sub (local.get $ui) (local.get $ti))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $ur f64) (local $ui f64) (local $vr f64) (local $vi f64)
    (local.set $ur (f64.const 1.0)) (local.set $ui (f64.const 0.25))
    (local.set $vr (f64.const -0.5)) (local.set $vi (f64.const 0.75))
    (loop $L
      ;; Multiply by unit-circle twiddle (0.99995, 0.0099998) and damp by 0.5 to prevent overflow
      (call $butterfly
        (f64.mul (local.get $ur) (f64.const 0.5)) (f64.mul (local.get $ui) (f64.const 0.5))
        (f64.mul (local.get $vr) (f64.const 0.5)) (f64.mul (local.get $vi) (f64.const 0.5))
        (f64.const 0.99995) (f64.const 0.0099998))
      (local.set $vi) (local.set $vr) (local.set $ui) (local.set $ur)
      ;; Re-inject small bias so signal stays non-zero
      (local.set $ur (f64.add (local.get $ur) (f64.const 0.01)))
      (local.set $vi (f64.sub (local.get $vi) (f64.const 0.005)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 400000)))
    )
    (i32.xor
      (i32.wrap_i64 (i64.reinterpret_f64 (local.get $ur)))
      (i32.wrap_i64 (i64.reinterpret_f64 (local.get $vi))))
  )
)
