(module
  (type $arr (array i32))
  (func (export "sanity") (result i32)
    (array.get $arr (array.new_fixed $arr 2 (i32.const 12345) (i32.const 99)) (i32.const 0))
  )
  (func (export "test") (result i32)
    (array.get $arr (array.new_fixed $arr 2 (i32.const 1) (i32.const 2)) (i32.const 2))
  )
)
