(module
  (tag $e (param i32))
  (func (export "test") (result i32)
    try (result i32)
      try (result i32)
        try (result i32)
          i32.const 42
          throw $e
        delegate 1
      catch $e
        drop
        i32.const 999
      end
    catch $e
    end
  )
)
