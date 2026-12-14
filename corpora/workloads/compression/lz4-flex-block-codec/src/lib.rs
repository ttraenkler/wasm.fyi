const SRC: &[u8] = include_bytes!("fixture.json");

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut acc: u32 = 2166136261;
    for _ in 0..12 {
        let comp = lz4_flex::block::compress(SRC);
        let dec = lz4_flex::block::decompress(&comp, SRC.len()).unwrap();
        acc = (acc ^ (comp.len() as u32) ^ (dec.len() as u32) ^ (dec[42] as u32)).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
