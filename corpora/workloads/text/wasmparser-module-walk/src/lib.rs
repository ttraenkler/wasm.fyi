use wasmparser::{Parser, Payload, Validator};

fn build_synth_wasm(n_funcs: usize) -> Vec<u8> {
    let mut out = vec![0x00, 0x61, 0x73, 0x6d, 0x01, 0x00, 0x00, 0x00];
    // Type section: 1 type (i32) -> i32
    out.extend_from_slice(&[1, 6, 1, 0x60, 1, 0x7f, 1, 0x7f]);
    // Function section: n_funcs of type 0
    let mut fsec = Vec::new();
    write_uleb(&mut fsec, n_funcs as u32);
    for _ in 0..n_funcs { fsec.push(0); }
    out.push(3); write_uleb(&mut out, fsec.len() as u32); out.extend_from_slice(&fsec);
    // Code section
    let mut csec = Vec::new();
    write_uleb(&mut csec, n_funcs as u32);
    for i in 0..n_funcs {
        let mut body = vec![0x00, 0x20, 0x00]; // 0 locals, local.get 0
        for k in 0..8 {
            body.push(0x41); write_sleb(&mut body, ((i + k) as i32) & 63);
            body.push(0x6a); // i32.add
        }
        body.push(0x0b); // end
        write_uleb(&mut csec, body.len() as u32);
        csec.extend_from_slice(&body);
    }
    out.push(10); write_uleb(&mut out, csec.len() as u32); out.extend_from_slice(&csec);
    out
}

fn write_uleb(buf: &mut Vec<u8>, mut v: u32) {
    loop {
        let mut b = (v & 0x7f) as u8;
        v >>= 7;
        if v != 0 { b |= 0x80; }
        buf.push(b);
        if v == 0 { break; }
    }
}
fn write_sleb(buf: &mut Vec<u8>, v: i32) { buf.push((v & 0x7f) as u8); }

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let wasm = build_synth_wasm(180);
    let mut acc: u32 = 2166136261;
    for _ in 0..6 {
        let mut val = Validator::new();
        val.validate_all(&wasm).unwrap();
        for payload in Parser::new(0).parse_all(&wasm) {
            match payload.unwrap() {
                Payload::CodeSectionEntry(body) => {
                    let mut ops = body.get_operators_reader().unwrap();
                    let mut n = 0u32;
                    while !ops.eof() { let _ = ops.read().unwrap(); n += 1; }
                    acc = (acc ^ n).wrapping_mul(16777619);
                }
                _ => {}
            }
        }
    }
    (acc & 0x7fffffff) as i32
}
