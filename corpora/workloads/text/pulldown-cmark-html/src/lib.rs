use pulldown_cmark::{html, Options, Parser};

const MD: &str = include_str!("fixture.md");

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let opts = Options::ENABLE_TABLES | Options::ENABLE_STRIKETHROUGH | Options::ENABLE_TASKLISTS;
    let mut acc: u32 = 2166136261;
    for _ in 0..4 {
        let parser = Parser::new_ext(MD, opts);
        let mut out = String::with_capacity(MD.len() * 2);
        html::push_html(&mut out, parser);
        acc = (acc ^ (out.len() as u32)).wrapping_mul(16777619);
        for &b in out.as_bytes().iter().step_by(31) {
            acc = (acc ^ (b as u32)).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
