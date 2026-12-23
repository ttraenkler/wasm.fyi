;; A JavaScript number is an f64 at the Wasm boundary; the suite's contract is `run() -> i32`.
(module
  (import "js" "run" (func $js (result f64)))
  (func (export "run") (result i32)
    (i32.trunc_sat_f64_u (call $js))))
