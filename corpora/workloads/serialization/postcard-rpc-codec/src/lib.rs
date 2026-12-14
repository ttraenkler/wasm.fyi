use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize)]
struct Frame {
    seq: u32,
    topic: String,
    metrics: Vec<i32>,
    flags: u16,
}

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let frames: Vec<Frame> = (0..256u32).map(|i| Frame {
        seq: i * 17 + 3,
        topic: format!("telemetry/node/{}", i % 16),
        metrics: vec![(i as i32) * 11, -((i as i32) * 7), (i as i32) * 23, 42],
        flags: (i & 0xff) as u16,
    }).collect();
    let mut acc: u32 = 2166136261;
    for _ in 0..8 {
        let bytes = postcard::to_allocvec(&frames).unwrap();
        let dec: Vec<Frame> = postcard::from_bytes(&bytes).unwrap();
        for f in &dec {
            let s: i32 = f.metrics.iter().sum();
            acc = (acc ^ f.seq ^ (s as u32) ^ (f.flags as u32) ^ (f.topic.len() as u32)).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
