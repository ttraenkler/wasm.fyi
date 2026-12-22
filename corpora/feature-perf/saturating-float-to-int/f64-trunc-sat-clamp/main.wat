(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $d f64) (local $acc i64) (local $pass i32)
    ;; Populate 1024 doubles with mix of normal, huge, negative, +-Inf, and NaN
    (loop $init
      (if (i32.eqz (i32.and (local.get $i) (i32.const 31)))
        (then (f64.store (i32.shl (local.get $i) (i32.const 3)) (f64.const nan)))
        (else
          (if (i32.eq (i32.and (local.get $i) (i32.const 31)) (i32.const 1))
            (then (f64.store (i32.shl (local.get $i) (i32.const 3)) (f64.const inf)))
            (else
              (if (i32.eq (i32.and (local.get $i) (i32.const 31)) (i32.const 2))
                (then (f64.store (i32.shl (local.get $i) (i32.const 3)) (f64.const -inf)))
                (else
                  (f64.store (i32.shl (local.get $i) (i32.const 3))
                    (f64.mul (f64.sub (f64.convert_i32_s (local.get $i)) (f64.const 512.0)) (f64.const 1.5e15)))))))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 1024)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $d (f64.load (i32.shl (local.get $i) (i32.const 3))))
        (local.set $acc (i64.xor (local.get $acc) (i64.extend_i32_u (i32.trunc_sat_f64_s (local.get $d)))))
        (local.set $acc (i64.add (local.get $acc) (i64.extend_i32_u (i32.trunc_sat_f64_u (local.get $d)))))
        (local.set $acc (i64.xor (local.get $acc) (i64.trunc_sat_f64_s (local.get $d))))
        (local.set $acc (i64.add (local.get $acc) (i64.trunc_sat_f64_u (local.get $d))))
        (local.set $i (i32.add (local.get $i) (i32.const 1)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 1024)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 120)))
    )
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)
