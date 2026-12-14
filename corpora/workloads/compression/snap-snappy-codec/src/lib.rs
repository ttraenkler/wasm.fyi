const SRC: &[u8] = include_bytes!("fixture.json");

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut enc = snap::raw::Encoder::new();
    let mut dec = snap::raw::Decoder::new();
    let mut acc: u32 = 2166136261;
    for _ in 0..12 {
        let comp = enc.compress_vec(SRC).unwrap();
        let out = dec.decompress_vec(&comp).unwrap();
        acc = (acc ^ (comp.len() as u32) ^ (out.len() as u32) ^ (out[99] as u32)).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
