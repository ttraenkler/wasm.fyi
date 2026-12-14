use kurbo::{CubicBez, ParamCurveArclen, Point, Shape};

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut total = 0.0f64;
    for i in 0..400 {
        let f = i as f64;
        let c = CubicBez::new(
            Point::new(0.0, 0.0),
            Point::new(f * 0.3 + 10.0, f * 0.7 + 5.0),
            Point::new(f * 0.6 + 20.0, -(f * 0.4) - 8.0),
            Point::new(100.0 + f * 0.1, 25.0),
        );
        let len = c.arclen(1e-3);
        let bb = c.bounding_box();
        total += len + bb.area() * 0.001;
    }
    ((total * 100.0) as i64 & 0x7fffffff) as i32
}
