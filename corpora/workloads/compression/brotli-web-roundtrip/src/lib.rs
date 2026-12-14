use std::io::{Read, Write};

const PAYLOAD: &[u8] = include_bytes!("fixture.json");

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut comp = Vec::with_capacity(8192);
    {
        let mut w = brotli::CompressorWriter::new(&mut comp, 4096, 3, 20);
        w.write_all(PAYLOAD).unwrap();
    }
    let mut acc: u32 = 2166136261;
    let mut out = Vec::with_capacity(PAYLOAD.len());
    for _ in 0..4 {
        out.clear();
        let mut r = brotli::Decompressor::new(comp.as_slice(), 4096);
        r.read_to_end(&mut out).unwrap();
        acc = (acc ^ (comp.len() as u32) ^ (out.len() as u32) ^ (out[17] as u32)).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
