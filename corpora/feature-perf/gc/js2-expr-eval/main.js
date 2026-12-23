function node(kind, value, left, right) {
  return { kind: kind, value: value, left: left, right: right };
}

function peek(p) {
  return p.pos < p.src.length ? p.src.charCodeAt(p.pos) : 0;
}

function skipWs(p) {
  while (peek(p) === 32) p.pos = p.pos + 1;
}

function parseAtom(p) {
  skipWs(p);
  if (peek(p) === 40) {
    p.pos = p.pos + 1;
    const e = parseAdd(p);
    skipWs(p);
    if (peek(p) === 41) p.pos = p.pos + 1;
    return e;
  }
  let v = 0;
  while (peek(p) >= 48 && peek(p) <= 57) {
    v = v * 10 + (peek(p) - 48);
    p.pos = p.pos + 1;
  }
  return node(0, v, null, null);
}

function parseMul(p) {
  let left = parseAtom(p);
  while (true) {
    skipWs(p);
    const c = peek(p);
    if (c !== 42 && c !== 47) return left;
    p.pos = p.pos + 1;
    left = node(c, 0, left, parseAtom(p));
  }
}

function parseAdd(p) {
  let left = parseMul(p);
  while (true) {
    skipWs(p);
    const c = peek(p);
    if (c !== 43 && c !== 45) return left;
    p.pos = p.pos + 1;
    left = node(c, 0, left, parseMul(p));
  }
}

function evaluate(e) {
  if (e.kind === 0) return e.value;
  const a = evaluate(e.left);
  const b = evaluate(e.right);
  if (e.kind === 43) return (a + b) | 0;
  if (e.kind === 45) return (a - b) | 0;
  if (e.kind === 42) return (a * b) | 0;
  return b === 0 ? 0 : (a / b) | 0;
}

// Low 32 bits of an unsigned product (a * b can exceed 2^53).
function mul32(a, b) {
  const lo = (a & 65535) * b;
  const hi = ((a >>> 16) * b) & 65535;
  return (lo + hi * 65536) >>> 0;
}

const EXPRS = [
  "(12 + 34) * (56 - 19) + 1024 / (16 + 16) - 7 * 13",
  "((3 + 5) * 2 - 4) * ((9 + 11) / 5 + 17) + 99",
  "1000 - (23 * 17 + 45) + (8192 / 32) * (14 - 9)",
  "((19 + 23) * (31 - 12) + 77) / 3 + (41 * 19 - 200)",
];

export function run() {
  let acc = 2166136261;
  for (let iter = 0; iter < 200; iter++) {
    for (let i = 0; i < EXPRS.length; i++) {
      const ast = parseAdd({ src: EXPRS[i], pos: 0 });
      acc = mul32((acc ^ evaluate(ast)) >>> 0, 16777619);
    }
  }
  return acc & 0x7fffffff;
}
