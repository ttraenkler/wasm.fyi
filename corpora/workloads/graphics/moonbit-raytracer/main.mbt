fn trace(
  sx : Array[Double], sy : Array[Double], sz : Array[Double], sr : Array[Double],
  ox : Double, oy : Double, oz : Double, dx : Double, dy : Double, dz : Double, depth : Int
) -> Double {
  let mut min_t = 1.0e9
  let mut hit = -1
  for i = 0; i < 6; i = i + 1 {
    let ocx = ox - sx[i]; let ocy = oy - sy[i]; let ocz = oz - sz[i]
    let b = ocx * dx + ocy * dy + ocz * dz
    let c = ocx * ocx + ocy * ocy + ocz * ocz - sr[i] * sr[i]
    let disc = b * b - c
    if disc > 0.0 {
      let t = -b - disc.sqrt()
      if t > 0.001 && t < min_t { min_t = t; hit = i }
    }
  }
  if hit < 0 { return 0.15 + 0.35 * (dy + 0.5) }
  let hx = ox + dx * min_t; let hy = oy + dy * min_t; let hz = oz + dz * min_t
  let inv_r = 1.0 / sr[hit]
  let nx = (hx - sx[hit]) * inv_r; let ny = (hy - sy[hit]) * inv_r; let nz = (hz - sz[hit]) * inv_r
  let mut diff = nx * 0.577 + ny * 0.577 - nz * 0.577
  if diff < 0.0 { diff = 0.0 }
  let mut col = 0.1 + 0.7 * diff
  if depth > 0 {
    let dot = dx * nx + dy * ny + dz * nz
    col = col * 0.7 + 0.3 * trace(sx, sy, sz, sr, hx, hy, hz, dx - 2.0 * dot * nx, dy - 2.0 * dot * ny, dz - 2.0 * dot * nz, depth - 1)
  }
  col
}

pub fn run() -> Int {
  let sx : Array[Double] = [-1.2, 0.0, 1.3, 0.2, -0.5, 0.8]
  let sy : Array[Double] = [0.0, 0.2, -0.1, 1.1, -0.7, 0.7]
  let sz : Array[Double] = [3.5, 4.2, 3.8, 5.0, 3.0, 4.6]
  let sr : Array[Double] = [0.7, 0.9, 0.65, 0.55, 0.45, 0.5]
  let mut sum = 0.0
  for y = 0; y < 64; y = y + 1 {
    let py = (y.to_double() - 32.0) / 32.0
    for x = 0; x < 64; x = x + 1 {
      let px = (x.to_double() - 32.0) / 32.0
      let inv_len = 1.0 / (px * px + py * py + 1.0).sqrt()
      sum = sum + trace(sx, sy, sz, sr, 0.0, 0.0, 0.0, px * inv_len, py * inv_len, inv_len, 2)
    }
  }
  (sum * 1000.0).to_int() & 0x7fffffff
}
