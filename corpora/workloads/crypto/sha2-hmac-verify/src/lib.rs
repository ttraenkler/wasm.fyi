use hmac::{Hmac, Mac};
use sha2::{Digest, Sha256};

type HmacSha256 = Hmac<Sha256>;

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut buf = vec![0u8; 4096];
    for (i, b) in buf.iter_mut().enumerate() { *b = ((i * 73 + 19) & 0xff) as u8; }
    let mut key = [0x42u8; 32];
    for round in 0..32u8 {
        let mut mac = HmacSha256::new_from_slice(&key).unwrap();
        mac.update(&buf);
        mac.update(&[round]);
        let tag = mac.finalize().into_bytes();
        let digest = Sha256::digest(&tag);
        key.copy_from_slice(&digest);
    }
    let v = u32::from_le_bytes([key[0], key[1], key[2], key[3]]);
    (v & 0x7fffffff) as i32
}
