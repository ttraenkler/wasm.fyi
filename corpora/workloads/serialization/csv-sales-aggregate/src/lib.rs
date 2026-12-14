const DATA: &[u8] = include_bytes!("fixture.csv");

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut totals = [0u64; 4];
    let mut rdr = csv::Reader::from_reader(DATA);
    for rec in rdr.records() {
        let r = rec.unwrap();
        let idx = match &r[1] { "us-west" => 0, "us-east" => 1, "eu-central" => 2, _ => 3 };
        let qty: u64 = r[3].parse().unwrap();
        let price: u64 = r[4].parse().unwrap();
        totals[idx] = totals[idx].wrapping_add(qty * price + r[5].len() as u64);
    }
    let h = totals[0] ^ totals[1].rotate_left(7) ^ totals[2].rotate_left(13) ^ totals[3].rotate_left(19);
    ((h ^ (h >> 32)) as u32 & 0x7fffffff) as i32
}
