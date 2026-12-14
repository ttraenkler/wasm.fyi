use lyon_tessellation::{
    math::point, path::Path, BuffersBuilder, FillOptions, FillTessellator, FillVertex, VertexBuffers,
};

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut tess = FillTessellator::new();
    let mut acc: u32 = 2166136261;
    for k in 0..16 {
        let mut pb = Path::builder();
        let cx = (k as f32) * 10.0;
        pb.begin(point(cx, 0.0));
        for i in 1..24 {
            let a = (i as f32) * 0.261799;
            let r = if i % 2 == 0 { 40.0 } else { 22.0 };
            pb.quadratic_bezier_to(
                point(cx + (a - 0.12).cos() * (r + 8.0), (a - 0.12).sin() * (r + 8.0)),
                point(cx + a.cos() * r, a.sin() * r),
            );
        }
        pb.close();
        let path = pb.build();
        let mut mesh: VertexBuffers<[f32; 2], u16> = VertexBuffers::new();
        tess.tessellate_path(
            &path,
            &FillOptions::default().with_tolerance(0.25),
            &mut BuffersBuilder::new(&mut mesh, |v: FillVertex| v.position().to_array()),
        ).unwrap();
        acc = (acc ^ (mesh.vertices.len() as u32) ^ ((mesh.indices.len() as u32) << 8)).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
