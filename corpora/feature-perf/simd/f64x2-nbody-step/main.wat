(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $j i32) (local $p0 v128) (local $p1 v128) (local $d v128) (local $r2 v128) (local $inv v128) (local $acc v128)
    ;; 256 2D bodies (x, y) as f64x2 = 4096 bytes
    (loop $init
      (f64.store (i32.shl (local.get $i) (i32.const 4)) (f64.add (f64.convert_i32_s (local.get $i)) (f64.const 0.5)))
      (f64.store (i32.add (i32.shl (local.get $i) (i32.const 4)) (i32.const 8)) (f64.mul (f64.convert_i32_s (local.get $i)) (f64.const -0.75)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 256)))
    )
    (local.set $acc (v128.const f64x2 0.0 0.0))
    (local.set $i (i32.const 0))
    (loop $outer
      (local.set $p0 (v128.load (i32.shl (local.get $i) (i32.const 4))))
      (local.set $j (i32.add (local.get $i) (i32.const 1)))
      (loop $inner
        (if (i32.lt_u (local.get $j) (i32.const 256))
          (then
            (local.set $p1 (v128.load (i32.shl (local.get $j) (i32.const 4))))
            (local.set $d (f64x2.sub (local.get $p1) (local.get $p0)))
            (local.set $r2 (f64x2.add (f64x2.mul (local.get $d) (local.get $d)) (v128.const f64x2 0.25 0.25)))
            (local.set $inv (f64x2.div (v128.const f64x2 0.01 0.01) (f64x2.mul (local.get $r2) (f64x2.sqrt (local.get $r2)))))
            (local.set $acc (f64x2.add (local.get $acc) (f64x2.mul (local.get $d) (local.get $inv))))
            (local.set $j (i32.add (local.get $j) (i32.const 1)))
            (br $inner)))
      )
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $i) (i32.const 256)))
    )
    (i32.xor
      (i32.wrap_i64 (i64.reinterpret_f64 (f64x2.extract_lane 0 (local.get $acc))))
      (i32.wrap_i64 (i64.reinterpret_f64 (f64x2.extract_lane 1 (local.get $acc)))))
  )
)
