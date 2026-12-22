(module
  (memory i64 2)
  ;; 8192 slots x 8 bytes (key: i32, val: i32) = 65536 bytes
  (func (export "run") (result i32)
    (local $i i32) (local $k i32) (local $slot i64) (local $cur i32) (local $acc i32)
    (memory.fill (i64.const 0) (i32.const 0) (i64.const 65536))
    ;; Insert 4096 non-zero keys
    (local.set $i (i32.const 1))
    (loop $ins
      (local.set $k (i32.or (i32.mul (local.get $i) (i32.const 2654435761)) (i32.const 1)))
      (local.set $slot (i64.extend_i32_u (i32.and (i32.shr_u (local.get $k) (i32.const 19)) (i32.const 8191))))
      (loop $probe_ins
        (if (i32.eqz (i32.load (i64.shl (local.get $slot) (i64.const 3))))
          (then
            (i32.store (i64.shl (local.get $slot) (i64.const 3)) (local.get $k))
            (i32.store (i64.add (i64.shl (local.get $slot) (i64.const 3)) (i64.const 4)) (i32.mul (local.get $i) (i32.const 7))))
          (else
            (local.set $slot (i64.and (i64.add (local.get $slot) (i64.const 1)) (i64.const 8191)))
            (br $probe_ins)))
      )
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $ins (i32.le_u (local.get $i) (i32.const 4096)))
    )
    ;; 40k lookups
    (local.set $i (i32.const 1))
    (loop $lkp
      (local.set $k (i32.or (i32.mul (i32.add (i32.and (local.get $i) (i32.const 4095)) (i32.const 1)) (i32.const 2654435761)) (i32.const 1)))
      (local.set $slot (i64.extend_i32_u (i32.and (i32.shr_u (local.get $k) (i32.const 19)) (i32.const 8191))))
      (block $found
        (loop $probe_lkp
          (local.set $cur (i32.load (i64.shl (local.get $slot) (i64.const 3))))
          (br_if $found (i32.eqz (local.get $cur)))
          (if (i32.eq (local.get $cur) (local.get $k))
            (then
              (local.set $acc (i32.xor (local.get $acc) (i32.load (i64.add (i64.shl (local.get $slot) (i64.const 3)) (i64.const 4)))))
              (br $found)))
          (local.set $slot (i64.and (i64.add (local.get $slot) (i64.const 1)) (i64.const 8191)))
          (br $probe_lkp)
        )
      )
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $lkp (i32.le_u (local.get $i) (i32.const 120000)))
    )
    (local.get $acc)
  )
)
