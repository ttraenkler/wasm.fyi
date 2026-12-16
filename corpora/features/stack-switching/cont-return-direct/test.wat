(module
  (type $fn (func (result i32)))
  (type $ct (cont $fn))
  (elem declare func $direct)
  (func $direct (type $fn) (i32.const 77))
  (func (export "test") (result i32)
    (resume $ct (cont.new $ct (ref.func $direct)))
  )
)
