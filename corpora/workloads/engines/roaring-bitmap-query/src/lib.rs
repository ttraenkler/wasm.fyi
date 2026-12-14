use roaring::RoaringBitmap;

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut sets: Vec<RoaringBitmap> = (0..8).map(|_| RoaringBitmap::new()).collect();
    for i in 0..40_000u32 {
        sets[(i % 8) as usize].insert(i * 3);
        if i % 3 == 0 { sets[((i + 1) % 8) as usize].insert(i * 3); }
        if i % 5 == 0 { sets[((i + 2) % 8) as usize].insert(i * 3); }
    }
    let mut acc: u64 = 0;
    for i in 0..8 {
        let a = &sets[i];
        let b = &sets[(i + 1) % 8];
        let c = &sets[(i + 2) % 8];
        acc = acc.wrapping_add((a & b).len());
        acc = acc.wrapping_add((a | c).len());
        acc = acc.wrapping_add((a - c).len());
    }
    (acc as u32 & 0x7fffffff) as i32
}
