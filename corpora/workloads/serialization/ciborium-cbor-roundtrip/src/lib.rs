use serde::{Deserialize, Serialize};

#[derive(Serialize, Deserialize)]
struct Record {
    id: u64,
    author: String,
    likes: u32,
    retweets: u32,
    tags: Vec<String>,
    score: f64,
}

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let items: Vec<Record> = (0..128usize).map(|i| Record {
        id: 1_000_000 + (i as u64) * 31,
        author: format!("user_{i}"),
        likes: ((i * 73) % 5000) as u32,
        retweets: ((i * 19) % 800) as u32,
        tags: vec!["wasm".into(), format!("t{}", i % 8)],
        score: (i as f64) * 0.125 + 1.5,
    }).collect();
    let mut buf = Vec::with_capacity(16384);
    let mut acc: u32 = 2166136261;
    for _ in 0..5 {
        buf.clear();
        ciborium::into_writer(&items, &mut buf).unwrap();
        let dec: Vec<Record> = ciborium::from_reader(buf.as_slice()).unwrap();
        for r in &dec {
            let v = (r.id as u32).wrapping_add(r.likes).wrapping_add(r.retweets).wrapping_add(r.author.len() as u32).wrapping_add(r.tags.len() as u32);
            acc = (acc ^ v).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
