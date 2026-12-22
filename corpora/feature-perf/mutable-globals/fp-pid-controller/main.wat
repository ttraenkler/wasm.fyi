(module
  (global $integ (export "pid_integral") (mut f64) (f64.const 0.0))
  (global $prev_err (export "pid_prev_err") (mut f64) (f64.const 0.0))
  (global $plant (export "plant_pos") (mut f32) (f32.const 0.0))
  (global $vel (export "plant_vel") (mut f32) (f32.const 0.0))

  (func $tick (param $target f64)
    (local $err f64) (local $deriv f64) (local $ctrl f64)
    (local.set $err (f64.sub (local.get $target) (f64.promote_f32 (global.get $plant))))
    (global.set $integ (f64.add (f64.mul (global.get $integ) (f64.const 0.999)) (f64.mul (local.get $err) (f64.const 0.01))))
    (local.set $deriv (f64.sub (local.get $err) (global.get $prev_err)))
    (global.set $prev_err (local.get $err))
    (local.set $ctrl
      (f64.add
        (f64.mul (local.get $err) (f64.const 0.35))
        (f64.add (f64.mul (global.get $integ) (f64.const 0.12)) (f64.mul (local.get $deriv) (f64.const 0.08)))))
    (global.set $vel (f32.add (f32.mul (global.get $vel) (f32.const 0.96)) (f32.demote_f64 (f64.mul (local.get $ctrl) (f64.const 0.05)))))
    (global.set $plant (f32.add (global.get $plant) (global.get $vel)))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $target f64)
    (global.set $integ (f64.const 0.0))
    (global.set $prev_err (f64.const 0.0))
    (global.set $plant (f32.const 0.0))
    (global.set $vel (f32.const 0.0))
    (loop $L
      (local.set $target (select (f64.const 10.0) (f64.const -5.0) (i32.eqz (i32.and (local.get $i) (i32.const 1024)))))
      (call $tick (local.get $target))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 200000)))
    )
    (i32.xor
      (i32.reinterpret_f32 (global.get $plant))
      (i32.wrap_i64 (i64.reinterpret_f64 (global.get $integ))))
  )
)
