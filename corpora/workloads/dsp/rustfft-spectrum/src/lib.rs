use rustfft::{num_complex::Complex, FftPlanner};

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut planner = FftPlanner::<f32>::new();
    let fft = planner.plan_fft_forward(1024);
    let mut buf = vec![Complex { re: 0.0f32, im: 0.0f32 }; 1024];
    let mut sum = 0.0f64;
    for frame in 0..16 {
        let f0 = 0.05 + (frame as f32) * 0.01;
        for (i, c) in buf.iter_mut().enumerate() {
            let t = i as f32;
            c.re = (t * f0).sin() + 0.5 * (t * f0 * 3.0).cos();
            c.im = 0.0;
        }
        fft.process(&mut buf);
        for c in &buf[..64] {
            sum += (c.re * c.re + c.im * c.im).sqrt() as f64;
        }
    }
    ((sum * 100.0) as i64 & 0x7fffffff) as i32
}
