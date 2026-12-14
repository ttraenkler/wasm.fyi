#[no_mangle]
pub extern "C" fn run() -> i32 {
    let (w, h) = (96u32, 96u32);
    let mut rgba = vec![0u8; (w * h * 4) as usize];
    for y in 0..h {
        for x in 0..w {
            let idx = ((y * w + x) * 4) as usize;
            rgba[idx] = ((x * 3 + y) & 0xff) as u8;
            rgba[idx + 1] = ((x ^ y) * 2 & 0xff) as u8;
            rgba[idx + 2] = ((y * 5 + 17) & 0xff) as u8;
            rgba[idx + 3] = 255;
        }
    }
    let mut encoded = Vec::new();
    {
        let mut enc = png::Encoder::new(&mut encoded, w, h);
        enc.set_color(png::ColorType::Rgba);
        enc.set_depth(png::BitDepth::Eight);
        enc.set_compression(png::Compression::Fast);
        let mut writer = enc.write_header().unwrap();
        writer.write_image_data(&rgba).unwrap();
    }
    let dec = png::Decoder::new(encoded.as_slice());
    let mut reader = dec.read_info().unwrap();
    let mut out = vec![0u8; reader.output_buffer_size()];
    let info = reader.next_frame(&mut out).unwrap();
    let mut acc: u32 = 2166136261;
    for &b in out[..info.buffer_size()].iter().step_by(13) {
        acc = (acc ^ (b as u32)).wrapping_mul(16777619);
    }
    (acc & 0x7fffffff) as i32
}
