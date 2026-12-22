(module
  (type $arr (array (mut i32)))
  (func (export "run") (result i32)
    (local $a (ref $arr)) (local $n i32) (local $i i32) (local $j i32) (local $gap i32) (local $tmp i32) (local $x i32) (local $chk i32)
    (local.set $n (i32.const 4096))
    (local.set $a (array.new_default $arr (local.get $n)))
    (local.set $x (i32.const 0x12345678))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (array.set $arr (local.get $a) (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $init (i32.lt_u (local.get $i) (array.len (local.get $a))))
    )
    ;; Shellsort
    (local.set $gap (i32.shr_u (local.get $n) (i32.const 1)))
    (loop $gaps
      (if (i32.gt_u (local.get $gap) (i32.const 0))
        (then
          (local.set $i (local.get $gap))
          (loop $outer
            (local.set $tmp (array.get $arr (local.get $a) (local.get $i)))
            (local.set $j (local.get $i))
            (block $done_shift
              (loop $shift
                (br_if $done_shift (i32.lt_u (local.get $j) (local.get $gap)))
                (br_if $done_shift (i32.le_s (array.get $arr (local.get $a) (i32.sub (local.get $j) (local.get $gap))) (local.get $tmp)))
                (array.set $arr (local.get $a) (local.get $j) (array.get $arr (local.get $a) (i32.sub (local.get $j) (local.get $gap))))
                (local.set $j (i32.sub (local.get $j) (local.get $gap)))
                (br $shift)
              )
            )
            (array.set $arr (local.get $a) (local.get $j) (local.get $tmp))
            (local.set $i (i32.add (local.get $i) (i32.const 1)))
            (br_if $outer (i32.lt_u (local.get $i) (local.get $n)))
          )
          (local.set $gap (i32.shr_u (local.get $gap) (i32.const 1)))
          (br $gaps)))
    )
    ;; Checksum sorted array
    (local.set $i (i32.const 0))
    (loop $sum
      (local.set $chk (i32.xor (i32.rotl (local.get $chk) (i32.const 1)) (array.get $arr (local.get $a) (local.get $i))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $sum (i32.lt_u (local.get $i) (local.get $n)))
    )
    (local.get $chk)
  )
)
