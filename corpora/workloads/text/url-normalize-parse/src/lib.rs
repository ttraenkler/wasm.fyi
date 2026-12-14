use url::Url;

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let base = Url::parse("https://cdn.wasm.fyi/v2/bench/index.html").unwrap();
    let mut acc: u32 = 2166136261;
    for i in 0..1000u32 {
        let rel = format!("../assets/mod_{}.wasm?ver={}&lang=rust%20mvp&q=a%2Bb#sec{}", i % 64, i, i % 10);
        let u = base.join(&rel).unwrap();
        let host_len = u.host_str().map(|s| s.len()).unwrap_or(0) as u32;
        let path_len = u.path().len() as u32;
        let qcount = u.query_pairs().count() as u32;
        acc = (acc ^ host_len ^ (path_len << 4) ^ qcount).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
