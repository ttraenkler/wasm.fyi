use similar::{ChangeTag, TextDiff};

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut a = String::with_capacity(16384);
    let mut b = String::with_capacity(16384);
    for i in 0..400 {
        a.push_str(&format!("line {i:04}: value={} status=ok\n", i * 7));
        if i % 11 == 0 {
            b.push_str(&format!("line {i:04}: value={} status=updated\n", i * 7 + 1));
        } else if i % 17 != 0 {
            b.push_str(&format!("line {i:04}: value={} status=ok\n", i * 7));
        }
        if i % 23 == 0 {
            b.push_str(&format!("inserted {i:04}: extra metadata\n"));
        }
    }
    let mut acc: u32 = 2166136261;
    for _ in 0..8 {
        let diff = TextDiff::from_lines(&a, &b);
        for change in diff.iter_all_changes() {
            let tag = match change.tag() { ChangeTag::Delete => 1, ChangeTag::Insert => 2, ChangeTag::Equal => 3 };
            acc = (acc ^ (tag * 31 + change.value().len() as u32)).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
