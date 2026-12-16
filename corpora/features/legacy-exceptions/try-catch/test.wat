(module
  (tag $e1 (param i32))
  (func (export "test") (result i32)
    try (result i32)
      i32.const 30
      throw $e1
    catch $e1
    end
  )
)
