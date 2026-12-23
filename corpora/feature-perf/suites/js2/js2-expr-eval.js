class Expr {
  constructor(kind, value, left, right) {
    this.kind = kind;
    this.value = value;
    this.left = left;
    this.right = right;
  }
}

class Parser {
  constructor(src) {
    this.src = src;
    this.pos = 0;
  }
  peek() {
    return this.pos < this.src.length ? this.src.charCodeAt(this.pos) : 0;
  }
  skipWs() {
    while (this.peek() === 32) this.pos = this.pos + 1;
  }
  parseAtom() {
    this.skipWs();
    if (this.peek() === 40) {
      this.pos = this.pos + 1;
      const e = this.parseAdd();
      this.skipWs();
      if (this.peek() === 41) this.pos = this.pos + 1;
      return e;
    }
    let v = 0;
    while (this.peek() >= 48 && this.peek() <= 57) {
      v = v * 10 + (this.peek() - 48);
      this.pos = this.pos + 1;
    }
    return new Expr(0, v, null, null);
  }
  parseMul() {
    let left = this.parseAtom();
    while (true) {
      this.skipWs();
      const c = this.peek();
      if (c !== 42 && c !== 47) return left;
      this.pos = this.pos + 1;
      left = new Expr(c, 0, left, this.parseAtom());
    }
  }
  parseAdd() {
    let left = this.parseMul();
    while (true) {
      this.skipWs();
      const c = this.peek();
      if (c !== 43 && c !== 45) return left;
      this.pos = this.pos + 1;
      left = new Expr(c, 0, left, this.parseMul());
    }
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
      const p = new Parser(EXPRS[i]);
      const ast = p.parseAdd();
      acc = mul32((acc ^ evaluate(ast)) >>> 0, 16777619);
    }
  }
  return acc & 0x7fffffff;
}
