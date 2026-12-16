(module
  (tag $e2 (param i32))
  (func (export "test") (result i32)
    (block $ca (result i32)
      (block $caught_all
        (try_table (catch_all $caught_all)
          (throw $e2 (i32.const 99))
        )
        (br $ca (i32.const 0))
      )
      (i32.const 25)
    )
  )
)
