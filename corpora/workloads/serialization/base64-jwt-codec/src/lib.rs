use base64::engine::general_purpose::URL_SAFE_NO_PAD;
use base64::Engine;

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut src = vec![0u8; 32768];
    let mut s: u32 = 0x9e3779b9;
    for b in &mut src {
        s = s.wrapping_mul(1664525).wrapping_add(1013904223);
        *b = (s >> 24) as u8;
    }
    let mut acc: u32 = 2166136261;
    for _ in 0..20 {
        let enc = URL_SAFE_NO_PAD.encode(&src);
        let dec = URL_SAFE_NO_PAD.decode(&enc).unwrap();
        acc = (acc ^ (enc.len() as u32) ^ (dec[0] as u32) ^ (dec[dec.len() - 1] as u32)).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
