(module
  (tag $e1 (param i32))
  (func (export "test") (result i32)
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
  )
)
