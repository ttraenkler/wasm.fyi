use chacha20poly1305::{aead::Aead, ChaCha20Poly1305, KeyInit, Nonce};

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let key = [0x33u8; 32];
    let cipher = ChaCha20Poly1305::new_from_slice(&key).unwrap();
    let mut msg = vec![0u8; 8192];
    for (i, b) in msg.iter_mut().enumerate() { *b = ((i * 53 + 11) & 0xff) as u8; }
    let mut acc: u32 = 2166136261;
    for i in 0..12u8 {
        let nonce_bytes = [i, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0, i];
        let nonce = Nonce::from_slice(&nonce_bytes);
        let ct = cipher.encrypt(nonce, msg.as_ref()).unwrap();
        let pt = cipher.decrypt(nonce, ct.as_ref()).unwrap();
        acc = (acc ^ (ct[ct.len() - 1] as u32) ^ (pt[123] as u32)).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
