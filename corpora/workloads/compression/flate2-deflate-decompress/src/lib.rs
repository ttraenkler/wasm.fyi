use flate2::read::DeflateDecoder;
use std::io::Read;

const COMPRESSED: &[u8] = include_bytes!("fixture.deflate");

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut acc: u32 = 2166136261;
    let mut out = Vec::with_capacity(45000);
    for _ in 0..10 {
        out.clear();
        let mut dec = DeflateDecoder::new(COMPRESSED);
        dec.read_to_end(&mut out).unwrap();
        acc = (acc ^ (out.len() as u32) ^ (out[100] as u32)).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
