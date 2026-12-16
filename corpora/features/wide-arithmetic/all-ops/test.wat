(module
  (func (export "test") (result i32)
    (local $lo i64) (local $hi i64) (local $acc i64)
    ;; add128 with carry out of low 64 bits
    (i64.add128 (i64.const -1) (i64.const 1) (i64.const 2) (i64.const 3))
    (local.set $hi) (local.set $lo)
    (local.set $acc (i64.xor (local.get $lo) (i64.shl (local.get $hi) (i64.const 8))))
    ;; sub128 with borrow
    (i64.sub128 (i64.const 0) (i64.const 5) (i64.const 1) (i64.const 2))
    (local.set $hi) (local.set $lo)
    (local.set $acc (i64.xor (local.get $acc) (i64.add (local.get $lo) (local.get $hi))))
    ;; mul_wide_u & mul_wide_s
    (i64.mul_wide_u (i64.const 0x100000000) (i64.const 0x200000003))
    (local.set $hi) (local.set $lo)
    (local.set $acc (i64.xor (local.get $acc) (i64.xor (local.get $lo) (local.get $hi))))
    (i64.mul_wide_s (i64.const -1000000000000) (i64.const 1000000000000))
    (local.set $hi) (local.set $lo)
    (local.set $acc (i64.xor (local.get $acc) (i64.xor (local.get $lo) (local.get $hi))))
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)
