use aho_corasick::AhoCorasick;

const TEXT: &str = include_str!("fixture.txt");

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let patterns = [
        "wasm", "runtime", "compiler", "interpreter", "benchmark", "memory",
        "linear", "module", "export", "import", "sandbox", "latency",
        "throughput", "jit", "aot", "stack", "register", "vector",
    ];
    let ac = AhoCorasick::new(patterns).unwrap();
    let mut acc: u32 = 2166136261;
    for _ in 0..5 {
        for m in ac.find_iter(TEXT) {
            acc = (acc ^ (m.pattern().as_u32() * 31 + m.start() as u32)).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
