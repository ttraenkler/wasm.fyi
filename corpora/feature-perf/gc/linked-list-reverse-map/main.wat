(module
  (type $cons (struct (field (mut i32)) (field (mut (ref null $cons)))))
  (func (export "run") (result i32)
    (local $i i32) (local $head (ref null $cons)) (local $prev (ref null $cons))
    (local $cur (ref null $cons)) (local $next (ref null $cons)) (local $node (ref $cons)) (local $acc i32)
    ;; Build 20000-node list
    (loop $build
      (local.set $head (struct.new $cons (i32.mul (local.get $i) (i32.const 17)) (local.get $head)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $build (i32.lt_u (local.get $i) (i32.const 20000)))
    )
    ;; In-place reverse 3 times (stresses GC write barriers)
    (local.set $i (i32.const 0))
    (loop $rev_outer
      (local.set $prev (ref.null $cons))
      (local.set $cur (local.get $head))
      (block $done_rev
        (loop $rev
          (local.set $node (br_on_null $done_rev (local.get $cur)))
          (local.set $next (struct.get $cons 1 (local.get $node)))
          (struct.set $cons 1 (local.get $node) (local.get $prev))
          (struct.set $cons 0 (local.get $node) (i32.xor (struct.get $cons 0 (local.get $node)) (local.get $i)))
          (local.set $prev (local.get $node))
          (local.set $cur (local.get $next))
          (br $rev)
        )
      )
      (local.set $head (local.get $prev))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $rev_outer (i32.lt_u (local.get $i) (i32.const 3)))
    )
    ;; Fold
    (local.set $cur (local.get $head))
    (block $done_fold
      (loop $fold
        (local.set $node (br_on_null $done_fold (local.get $cur)))
        (local.set $acc (i32.xor (i32.rotl (local.get $acc) (i32.const 3)) (struct.get $cons 0 (local.get $node))))
        (local.set $cur (struct.get $cons 1 (local.get $node)))
        (br $fold)
      )
    )
    (local.get $acc)
  )
)
