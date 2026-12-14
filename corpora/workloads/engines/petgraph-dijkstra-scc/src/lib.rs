use petgraph::algo::{dijkstra, tarjan_scc};
use petgraph::graph::DiGraph;

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut g = DiGraph::<u32, u32>::new();
    let nodes: Vec<_> = (0..400u32).map(|i| g.add_node(i)).collect();
    let mut s: u32 = 0x243f6a88;
    for i in 0..400usize {
        for _ in 0..5 {
            s = s.wrapping_mul(1664525).wrapping_add(1013904223);
            let dst = ((s >> 16) as usize) % 400;
            let w = ((s >> 8) & 63) + 1;
            g.add_edge(nodes[i], nodes[dst], w);
        }
    }
    let sccs = tarjan_scc(&g);
    let mut acc: u32 = sccs.len() as u32;
    for start in (0..400).step_by(25) {
        let dists = dijkstra(&g, nodes[start], None, |e| *e.weight());
        let sum: u32 = dists.values().copied().fold(0u32, u32::wrapping_add);
        acc = (acc ^ sum).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
