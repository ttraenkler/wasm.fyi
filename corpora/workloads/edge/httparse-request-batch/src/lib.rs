#[no_mangle]
pub extern "C" fn run() -> i32 {
    let req_bytes = concat!(
        "GET /api/v2/timeline?user=wasmfyi&limit=50 HTTP/1.1\r\n",
        "Host: edge.wasm.fyi\r\n",
        "User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)\r\n",
        "Accept: application/json, text/plain, */*\r\n",
        "Accept-Encoding: gzip, deflate, br\r\n",
        "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payload.sig\r\n",
        "X-Request-Id: 9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d\r\n",
        "X-Forwarded-For: 203.0.113.195, 70.41.3.18\r\n",
        "Cache-Control: no-cache\r\n",
        "\r\n"
    ).as_bytes();
    let mut acc: u32 = 2166136261;
    for _ in 0..4000 {
        let mut headers = [httparse::EMPTY_HEADER; 16];
        let mut req = httparse::Request::new(&mut headers);
        let res = req.parse(req_bytes).unwrap();
        let n = res.unwrap() as u32;
        acc = (acc ^ n ^ (req.headers.len() as u32) ^ (req.path.unwrap().len() as u32)).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
