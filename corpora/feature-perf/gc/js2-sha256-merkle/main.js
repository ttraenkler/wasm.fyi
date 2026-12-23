const K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98,
  0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786,
  0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8,
  0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
  0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819,
  0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a,
  0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7,
  0xc67178f2,
]);
const W = new Uint32Array(64);
const NODES = new Uint32Array(512 * 8);

function rotr(x, n) {
  return (x >>> n) | (x << (32 - n));
}

// Low 32 bits of an unsigned product (a * b can exceed 2^53).
function mul32(a, b) {
  const lo = (a & 65535) * b;
  const hi = ((a >>> 16) * b) & 65535;
  return (lo + hi * 65536) >>> 0;
}

function sha256Block(inA, inB, outOff) {
  for (let i = 0; i < 8; i++) W[i] = NODES[inA + i];
  for (let i = 0; i < 8; i++) W[8 + i] = NODES[inB + i];
  for (let i = 16; i < 64; i++) {
    const w15 = W[i - 15] | 0;
    const w2 = W[i - 2] | 0;
    const s0 = rotr(w15, 7) ^ rotr(w15, 18) ^ (w15 >>> 3);
    const s1 = rotr(w2, 17) ^ rotr(w2, 19) ^ (w2 >>> 10);
    W[i] = W[i - 16] + s0 + W[i - 7] + s1;
  }
  let a = 0x6a09e667;
  let b = 0xbb67ae85;
  let c = 0x3c6ef372;
  let d = 0xa54ff53a;
  let e = 0x510e527f;
  let f = 0x9b05688c;
  let g = 0x1f83d9ab;
  let h = 0x5be0cd19;
  for (let i = 0; i < 64; i++) {
    const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
    const ch = (e & f) ^ (~e & g);
    const t1 = (h + S1 + ch + K[i] + W[i]) | 0;
    const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
    const maj = (a & b) ^ (a & c) ^ (b & c);
    const t2 = (S0 + maj) | 0;
    h = g;
    g = f;
    f = e;
    e = (d + t1) | 0;
    d = c;
    c = b;
    b = a;
    a = (t1 + t2) | 0;
  }
  NODES[outOff + 0] = 0x6a09e667 + a;
  NODES[outOff + 1] = 0xbb67ae85 + b;
  NODES[outOff + 2] = 0x3c6ef372 + c;
  NODES[outOff + 3] = 0xa54ff53a + d;
  NODES[outOff + 4] = 0x510e527f + e;
  NODES[outOff + 5] = 0x9b05688c + f;
  NODES[outOff + 6] = 0x1f83d9ab + g;
  NODES[outOff + 7] = 0x5be0cd19 + h;
}

export function run() {
  let acc = 2166136261;
  for (let round = 0; round < 6; round++) {
    for (let i = 0; i < 256; i++) {
      const base = (256 + i) * 8;
      for (let j = 0; j < 8; j++) NODES[base + j] = (i * 31 + j * 17) ^ (round * 97);
    }
    for (let i = 255; i >= 1; i--) {
      sha256Block(i * 2 * 8, (i * 2 + 1) * 8, i * 8);
    }
    acc = mul32((acc ^ NODES[8] ^ NODES[9]) >>> 0, 16777619);
  }
  return acc & 0x7fffffff;
}
