(module
  (func $dispatch (param $k i32) (result i32)
    (block $d
      (block $c
        (block $b
          (block $a
            (br_table $a $b $c $d (local.get $k))
          )
          (return (i32.const 11))
        )
        (return (i32.const 22))
      )
      (return (i32.const 33))
    )
    (i32.const 44)
  )
  (func (export "test") (result i32)
    (local $i i32) (local $sum i32)
    (loop $L
      (local.set $sum (i32.add (local.get $sum) (call $dispatch (i32.and (local.get $i) (i32.const 3)))))
      (local.set $sum (i32.add (local.get $sum)
        (select (i32.const 5) (i32.const 3) (i32.and (local.get $i) (i32.const 1)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 16)))
    )
    ;; Dead code after br tests stack polymorphism
    (block $done (result i32)
      (br $done (local.get $sum))
      (unreachable)
      (i32.add (i32.const 1))
    )
  )
)
