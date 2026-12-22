(module
  (type $node (struct (field i32) (field (ref null $node)) (field (ref null $node))))

  (func $make (param $depth i32) (param $val i32) (result (ref $node))
    (if (i32.eqz (local.get $depth))
      (then (return (struct.new $node (local.get $val) (ref.null $node) (ref.null $node)))))
    (struct.new $node
      (local.get $val)
      (call $make (i32.sub (local.get $depth) (i32.const 1)) (i32.sub (i32.shl (local.get $val) (i32.const 1)) (i32.const 1)))
      (call $make (i32.sub (local.get $depth) (i32.const 1)) (i32.shl (local.get $val) (i32.const 1))))
  )

  (func $check (param $n (ref null $node)) (result i32)
    (local $r (ref $node))
    (if (ref.is_null (local.get $n)) (then (return (i32.const 0))))
    (local.set $r (ref.as_non_null (local.get $n)))
    (i32.add
      (struct.get $node 0 (local.get $r))
      (i32.sub (call $check (struct.get $node 1 (local.get $r))) (call $check (struct.get $node 2 (local.get $r)))))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $sum i32)
    (loop $L
      (local.set $sum (i32.add (local.get $sum) (call $check (call $make (i32.const 12) (i32.add (local.get $i) (i32.const 1))))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 4)))
    )
    (local.get $sum)
  )
)
