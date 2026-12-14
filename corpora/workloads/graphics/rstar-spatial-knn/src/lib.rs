use rstar::RTree;

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut pts = Vec::with_capacity(2048);
    let mut s: u32 = 0x517cc1b7;
    for _ in 0..2048 {
        s = s.wrapping_mul(1664525).wrapping_add(1013904223);
        let x = ((s >> 16) as f64) * 0.01;
        s = s.wrapping_mul(1664525).wrapping_add(1013904223);
        let y = ((s >> 16) as f64) * 0.01;
        pts.push([x, y]);
    }
    let tree = RTree::bulk_load(pts);
    let mut acc: u32 = 2166136261;
    for i in 0..128 {
        let q = [(i as f64) * 5.0, ((i * 37) % 650) as f64];
        for p in tree.nearest_neighbor_iter(&q).take(8) {
            acc = (acc ^ ((p[0] as u32).wrapping_mul(31) ^ (p[1] as u32))).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
