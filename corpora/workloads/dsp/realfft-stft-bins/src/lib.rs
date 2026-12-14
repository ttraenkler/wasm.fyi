use realfft::RealFftPlanner;

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut planner = RealFftPlanner::<f32>::new();
    let r2c = planner.plan_fft_forward(1024);
    let mut input = r2c.make_input_vec();
    let mut spectrum = r2c.make_output_vec();
    let mut scratch = r2c.make_scratch_vec();
    let mut energy = 0.0f64;
    for hop in 0..24 {
        for (i, x) in input.iter_mut().enumerate() {
            let t = (hop * 256 + i) as f32;
            let win = 0.5 * (1.0 - (std::f32::consts::TAU * (i as f32) / 1024.0).cos());
            *x = win * ((t * 0.08).sin() + 0.35 * (t * 0.21).cos());
        }
        r2c.process_with_scratch(&mut input, &mut spectrum, &mut scratch).unwrap();
        for c in &spectrum[..128] {
            energy += (c.re * c.re + c.im * c.im) as f64;
        }
    }
    ((energy * 10.0) as i64 & 0x7fffffff) as i32
}
