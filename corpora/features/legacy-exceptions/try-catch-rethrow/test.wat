(module
  (tag $e1 (param i32))
  (tag $e2 (param i32))
  (func (export "test") (result i32)
    (local $acc i32)
    try (result i32)
      i32.const 30
      throw $e1
    catch $e1
    end
    local.set $acc
    try (result i32)
      try
        i32.const 12
        throw $e1
      catch $e1
        drop
        rethrow 0
      end
      i32.const 0
    catch $e1
    end
    local.get $acc
    i32.add
    local.set $acc
    try (result i32)
      i32.const 99
      throw $e2
    catch_all
      i32.const 5
    end
    local.get $acc
    i32.add
  )
)
