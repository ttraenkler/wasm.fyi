use serde::Serialize;

#[derive(Serialize)]
struct Timeline { statuses: Vec<Status>, count: usize }
#[derive(Serialize)]
struct Status {
    id: u64,
    lang: &'static str,
    text: String,
    retweet_count: u32,
    favorite_count: u32,
    user: User,
    hashtags: [&'static str; 3],
}
#[derive(Serialize)]
struct User { id: u64, screen_name: String, followers_count: u32, verified: bool }

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut statuses = Vec::with_capacity(96);
    for i in 0..96usize {
        statuses.push(Status {
            id: 1750000000000 + (i as u64) * 7919,
            lang: ["en", "ja", "es", "de"][i % 4],
            text: format!("Shipping pure Wasm 1.0 benchmark #{i} with real libraries"),
            retweet_count: ((i * 37 + 11) % 2400) as u32,
            favorite_count: ((i * 89 + 23) % 9500) as u32,
            user: User {
                id: 10000 + (i as u64) * 13,
                screen_name: format!("dev_{i}"),
                followers_count: ((i * 197 + 500) % 250000) as u32,
                verified: i % 4 == 0,
            },
            hashtags: ["wasm", "rust", "bench"],
        });
    }
    let tl = Timeline { count: statuses.len(), statuses };
    let mut acc: u32 = 2166136261;
    for _ in 0..6 {
        let out = serde_json::to_vec(&tl).unwrap();
        for &b in &out {
            acc = (acc ^ (b as u32)).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
