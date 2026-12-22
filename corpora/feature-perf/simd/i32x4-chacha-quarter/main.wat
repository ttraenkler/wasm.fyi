(module
  (func (export "run") (result i32)
    (local $i i32) (local $a v128) (local $b v128) (local $c v128) (local $d v128) (local $t v128)
    (local.set $a (v128.const i32x4 0x61707865 0x3320646e 0x79622d32 0x6b206574))
    (local.set $b (v128.const i32x4 0x03020100 0x07060504 0x0b0a0908 0x0f0e0d0c))
    (local.set $c (v128.const i32x4 0x13121110 0x17161514 0x1b1a1918 0x1f1e1d1c))
    (local.set $d (v128.const i32x4 0x00000001 0x09000000 0x4a000000 0x00000000))
    (loop $L
      ;; a += b; d ^= a; d <<<= 16
      (local.set $a (i32x4.add (local.get $a) (local.get $b)))
      (local.set $t (v128.xor (local.get $d) (local.get $a)))
      (local.set $d (v128.or (i32x4.shl (local.get $t) (i32.const 16)) (i32x4.shr_u (local.get $t) (i32.const 16))))
      ;; c += d; b ^= c; b <<<= 12
      (local.set $c (i32x4.add (local.get $c) (local.get $d)))
      (local.set $t (v128.xor (local.get $b) (local.get $c)))
      (local.set $b (v128.or (i32x4.shl (local.get $t) (i32.const 12)) (i32x4.shr_u (local.get $t) (i32.const 20))))
      ;; a += b; d ^= a; d <<<= 8
      (local.set $a (i32x4.add (local.get $a) (local.get $b)))
      (local.set $t (v128.xor (local.get $d) (local.get $a)))
      (local.set $d (v128.or (i32x4.shl (local.get $t) (i32.const 8)) (i32x4.shr_u (local.get $t) (i32.const 24))))
      ;; c += d; b ^= c; b <<<= 7
      (local.set $c (i32x4.add (local.get $c) (local.get $d)))
      (local.set $t (v128.xor (local.get $b) (local.get $c)))
      (local.set $b (v128.or (i32x4.shl (local.get $t) (i32.const 7)) (i32x4.shr_u (local.get $t) (i32.const 25))))
      ;; rotate lane alignment
      (local.set $b (i8x16.shuffle 4 5 6 7 8 9 10 11 12 13 14 15 0 1 2 3 (local.get $b) (local.get $b)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 60000)))
    )
    (local.set $a (v128.xor (v128.xor (local.get $a) (local.get $b)) (v128.xor (local.get $c) (local.get $d))))
    (i32.xor
      (i32.xor (i32x4.extract_lane 0 (local.get $a)) (i32x4.extract_lane 1 (local.get $a)))
      (i32.xor (i32x4.extract_lane 2 (local.get $a)) (i32x4.extract_lane 3 (local.get $a))))
  )
)
