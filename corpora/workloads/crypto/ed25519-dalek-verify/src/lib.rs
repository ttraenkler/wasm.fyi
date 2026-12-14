use ed25519_dalek::{Signer, SigningKey, Verifier};

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut acc: u32 = 2166136261;
    for i in 0..8u8 {
        let mut seed = [0u8; 32];
        for (j, b) in seed.iter_mut().enumerate() { *b = i.wrapping_mul(31).wrapping_add(j as u8); }
        let sk = SigningKey::from_bytes(&seed);
        let vk = sk.verifying_key();
        let msg = [i; 64];
        let sig = sk.sign(&msg);
        vk.verify(&msg, &sig).unwrap();
        let sb = sig.to_bytes();
        acc = (acc ^ u32::from_le_bytes([sb[0], sb[1], sb[2], sb[3]])).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
