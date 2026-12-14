use nalgebra::{DMatrix, DVector};

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let n = 48usize;
    let mut acc = 0.0f64;
    for k in 0..4 {
        let a = DMatrix::from_fn(n, n, |r, c| {
            let base = (((r * 17 + c * 31 + k * 7) % 97) as f64 - 48.0) * 0.01;
            if r == c { base + 5.0 } else { base }
        });
        let b = DVector::from_fn(n, |r, _| ((r + k) as f64) * 0.1 + 1.0);
        let lu = a.clone().lu();
        let x = lu.solve(&b).unwrap();
        let qr = a.qr();
        let q = qr.q();
        acc += x.norm() + q[(0, 0)].abs() + q[(n - 1, n - 1)].abs();
    }
    ((acc * 100000.0) as i64 & 0x7fffffff) as i32
}
