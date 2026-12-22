(module
  (memory 1 1 shared)
  (func (export "run") (result i32)
    (local $i i32) (local $old32 i32) (local $new32 i32) (local $old64 i64) (local $new64 i64)
    (i32.atomic.store (i32.const 0) (i32.const 1))
    (i64.atomic.store (i32.const 64) (i64.const 1))
    (loop $L
      ;; i32 CAS update
      (loop $cas32
        (local.set $old32 (i32.atomic.load (i32.const 0)))
        (local.set $new32 (i32.xor (i32.mul (local.get $old32) (i32.const 1664525)) (local.get $i)))
        (br_if $cas32 (i32.ne (i32.atomic.rmw.cmpxchg (i32.const 0) (local.get $old32) (local.get $new32)) (local.get $old32)))
      )
      ;; i64 CAS update
      (loop $cas64
        (local.set $old64 (i64.atomic.load (i32.const 64)))
        (local.set $new64 (i64.add (local.get $old64) (i64.extend_i32_u (local.get $new32))))
        (br_if $cas64 (i64.ne (i64.atomic.rmw.cmpxchg (i32.const 64) (local.get $old64) (local.get $new64)) (local.get $old64)))
      )
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 45000)))
    )
    (i32.xor (i32.atomic.load (i32.const 0)) (i32.wrap_i64 (i64.atomic.load (i32.const 64))))
  )
)
