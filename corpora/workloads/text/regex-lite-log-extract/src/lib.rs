use regex_lite::Regex;

const LOGS: &str = include_str!("fixture.log");

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let re = Regex::new(r"(GET|POST) (/[^\s?]+)\?id=(\d+) HTTP/2 (\d{3}) (\d+)ms").unwrap();
    let mut acc: u32 = 2166136261;
    for cap in re.captures_iter(LOGS) {
        let id: u32 = cap[3].parse().unwrap();
        let code: u32 = cap[4].parse().unwrap();
        let ms: u32 = cap[5].parse().unwrap();
        acc = (acc ^ id ^ (code << 8) ^ ms).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
