const SX: StaticArray<f32> = [-1.2, 0.0, 1.3, 0.2, -0.5, 0.8];
const SY: StaticArray<f32> = [0.0, 0.2, -0.1, 1.1, -0.7, 0.7];
const SZ: StaticArray<f32> = [3.5, 4.2, 3.8, 5.0, 3.0, 4.6];
const SR: StaticArray<f32> = [0.7, 0.9, 0.65, 0.55, 0.45, 0.5];

function trace(ox: f32, oy: f32, oz: f32, dx: f32, dy: f32, dz: f32, depth: i32): f32 {
  let minT: f32 = 1e9;
  let hit = -1;
  for (let i = 0; i < 6; i++) {
    const ocx = ox - SX[i], ocy = oy - SY[i], ocz = oz - SZ[i];
    const b = ocx * dx + ocy * dy + ocz * dz;
    const c = ocx * ocx + ocy * ocy + ocz * ocz - SR[i] * SR[i];
    const disc = b * b - c;
    if (disc > 0.0) {
      const t = -b - Mathf.sqrt(disc);
      if (t > 0.001 && t < minT) { minT = t; hit = i; }
    }
  }
  if (hit < 0) return 0.15 + 0.35 * (dy + 0.5);
  const hx = ox + dx * minT, hy = oy + dy * minT, hz = oz + dz * minT;
  const invR: f32 = 1.0 / SR[hit];
  const nx = (hx - SX[hit]) * invR, ny = (hy - SY[hit]) * invR, nz = (hz - SZ[hit]) * invR;
  let diff = nx * 0.577 + ny * 0.577 - nz * 0.577;
  if (diff < 0.0) diff = 0.0;
  let col: f32 = 0.1 + 0.7 * diff;
  if (depth > 0) {
    const dot = dx * nx + dy * ny + dz * nz;
    col = col * 0.7 + 0.3 * trace(hx, hy, hz, dx - 2.0 * dot * nx, dy - 2.0 * dot * ny, dz - 2.0 * dot * nz, depth - 1);
  }
  return col;
}

export function main(): i32 {
  let sum: f64 = 0.0;
  for (let y = 0; y < 64; y++) {
    const py: f32 = (<f32>y - 32.0) / 32.0;
    for (let x = 0; x < 64; x++) {
      const px: f32 = (<f32>x - 32.0) / 32.0;
      const invLen: f32 = 1.0 / Mathf.sqrt(px * px + py * py + 1.0);
      sum += <f64>trace(0.0, 0.0, 0.0, px * invLen, py * invLen, invLen, 2);
    }
  }
  return <i32>(<i64>(sum * 1000.0) & 0x7fffffff);
}
