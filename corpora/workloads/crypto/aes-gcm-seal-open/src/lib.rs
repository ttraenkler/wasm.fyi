use aes_gcm::{aead::Aead, Aes256Gcm, KeyInit, Nonce};

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let key = [0x5au8; 32];
    let cipher = Aes256Gcm::new_from_slice(&key).unwrap();
    let mut msg = vec![0u8; 4096];
    for (i, b) in msg.iter_mut().enumerate() { *b = ((i * 31 + 7) & 0xff) as u8; }
    let mut acc: u32 = 2166136261;
    for i in 0..8u8 {
        let nonce_bytes = [i, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];
        let nonce = Nonce::from_slice(&nonce_bytes);
        let ct = cipher.encrypt(nonce, msg.as_ref()).unwrap();
        let pt = cipher.decrypt(nonce, ct.as_ref()).unwrap();
        acc = (acc ^ (ct[0] as u32) ^ (pt[4095] as u32)).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
