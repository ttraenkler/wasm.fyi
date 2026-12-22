(module
  (table $ext 256 externref)
  (func (export "run") (result i32)
    (local $i i32) (local $j i32) (local $cnt i32)
    (loop $outer
      (table.fill $ext (i32.const 0) (ref.null extern) (i32.const 128))
      (table.copy $ext $ext (i32.const 128) (i32.const 0) (i32.const 128))
      (local.set $j (i32.const 0))
      (loop $scan
        (local.set $cnt (i32.add (local.get $cnt) (ref.is_null (table.get $ext (local.get $j)))))
        (local.set $j (i32.add (local.get $j) (i32.const 4)))
        (br_if $scan (i32.lt_u (local.get $j) (i32.const 256)))
      )
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $i) (i32.const 1200)))
    )
    (local.get $cnt)
  )
)
