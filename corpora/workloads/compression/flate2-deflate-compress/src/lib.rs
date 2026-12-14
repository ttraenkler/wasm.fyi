use flate2::write::DeflateEncoder;
use flate2::Compression;
use std::io::Write;

const PAYLOAD: &[u8] = include_bytes!("fixture.json");

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut acc: u32 = 2166136261;
    for _ in 0..3 {
        let mut enc = DeflateEncoder::new(Vec::new(), Compression::default());
        enc.write_all(PAYLOAD).unwrap();
        let out = enc.finish().unwrap();
        acc = (acc ^ (out.len() as u32)).wrapping_mul(16777619);
        for &b in out.iter().step_by(17) {
            acc = (acc ^ (b as u32)).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
