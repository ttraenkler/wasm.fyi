use num_bigint::BigUint;

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut m_bytes = [0u8; 128];
    let mut e_bytes = [0u8; 64];
    for i in 0..128 { m_bytes[i] = ((i * 73 + 19) & 0xff) as u8; }
    m_bytes[0] |= 0x80;
    m_bytes[127] |= 1;
    for i in 0..64 { e_bytes[i] = ((i * 41 + 7) & 0xff) as u8; }
    let modulus = BigUint::from_bytes_be(&m_bytes);
    let exp = BigUint::from_bytes_be(&e_bytes);
    let mut acc: u32 = 2166136261;
    for i in 2..6u32 {
        let base = BigUint::from(65537u32 * i + 13);
        let res = base.modpow(&exp, &modulus);
        let b = res.to_bytes_le();
        acc = (acc ^ u32::from_le_bytes([b[0], b[1], b[2], b[3]])).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
