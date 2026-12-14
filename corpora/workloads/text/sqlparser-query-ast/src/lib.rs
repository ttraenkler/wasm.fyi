use sqlparser::dialect::GenericDialect;
use sqlparser::parser::Parser;

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let queries = [
        "SELECT u.id, u.name, COUNT(o.id) AS cnt, SUM(o.total) FROM users u INNER JOIN orders o ON u.id = o.user_id WHERE o.status = 'paid' AND o.total > 100 GROUP BY u.id, u.name HAVING COUNT(o.id) >= 3 ORDER BY cnt DESC LIMIT 50",
        "WITH recent AS (SELECT user_id, MAX(created_at) AS last_ts FROM events WHERE kind IN ('click', 'purchase') GROUP BY user_id) SELECT r.user_id, a.tier FROM recent r LEFT JOIN accounts a ON r.user_id = a.id WHERE a.active = true",
        "UPDATE inventory SET stock = stock - 1, updated_at = 1700000 WHERE sku = 'WASM-101' AND stock > 0",
    ];
    let dialect = GenericDialect {};
    let mut acc: u32 = 2166136261;
    for _ in 0..25 {
        for q in &queries {
            let ast = Parser::parse_sql(&dialect, q).unwrap();
            let s = ast[0].to_string();
            acc = (acc ^ (s.len() as u32) ^ (ast.len() as u32)).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
