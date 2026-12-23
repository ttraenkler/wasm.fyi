const SX = [-1.2, 0, 1.3, 0.2, -0.5, 0.8];
const SY = [0, 0.2, -0.1, 1.1, -0.7, 0.7];
const SZ = [3.5, 4.2, 3.8, 5, 3, 4.6];
const SR = [0.7, 0.9, 0.65, 0.55, 0.45, 0.5];

function trace(ox, oy, oz, dx, dy, dz, depth) {
  let minT = 1e9;
  let hit = -1;
  for (let i = 0; i < 6; i++) {
    const ocx = ox - SX[i];
    const ocy = oy - SY[i];
    const ocz = oz - SZ[i];
    const b = ocx * dx + ocy * dy + ocz * dz;
    const c = ocx * ocx + ocy * ocy + ocz * ocz - SR[i] * SR[i];
    const disc = b * b - c;
    if (disc > 0) {
      const t = -b - Math.sqrt(disc);
      if (t > 0.001 && t < minT) {
        minT = t;
        hit = i;
      }
    }
  }
  if (hit < 0) return 0.15 + 0.35 * (dy + 0.5);
  const hx = ox + dx * minT;
  const hy = oy + dy * minT;
  const hz = oz + dz * minT;
  const invR = 1 / SR[hit];
  const nx = (hx - SX[hit]) * invR;
  const ny = (hy - SY[hit]) * invR;
  const nz = (hz - SZ[hit]) * invR;
  let diff = nx * 0.577 + ny * 0.577 - nz * 0.577;
  if (diff < 0) diff = 0;
  let col = 0.1 + 0.7 * diff;
  if (depth > 0) {
    const dot = dx * nx + dy * ny + dz * nz;
    col = col * 0.7 + 0.3 * trace(hx, hy, hz, dx - 2 * dot * nx, dy - 2 * dot * ny, dz - 2 * dot * nz, depth - 1);
  }
  return col;
}

export function run() {
  let sum = 0;
  for (let y = 0; y < 64; y++) {
    const py = (y - 32) / 32;
    for (let x = 0; x < 64; x++) {
      const px = (x - 32) / 32;
      const invLen = 1 / Math.sqrt(px * px + py * py + 1);
      sum += trace(0, 0, 0, px * invLen, py * invLen, invLen, 2);
    }
  }
  return Math.trunc(sum * 1000) & 0x7fffffff;
}
