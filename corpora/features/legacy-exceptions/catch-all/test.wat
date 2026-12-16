(module
  (tag $e2 (param i32))
  (func (export "test") (result i32)
    try (result i32)
      i32.const 99
      throw $e2
    catch_all
      i32.const 5
    end
  )
)
