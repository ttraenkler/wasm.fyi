#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut data = vec![0u8; 65536];
    let mut s: u32 = 0x13579bdf;
    for b in &mut data {
        s = s.wrapping_mul(1664525).wrapping_add(1013904223);
        *b = (s >> 24) as u8;
    }
    let mut h = blake3::hash(&data);
    for _ in 0..3 {
        let mut hasher = blake3::Hasher::new();
        hasher.update(h.as_bytes());
        hasher.update(&data);
        h = hasher.finalize();
    }
    let b = h.as_bytes();
    let v = u32::from_le_bytes([b[0], b[1], b[2], b[3]]);
    (v & 0x7fffffff) as i32
}
