import { u128 } from "as-bignum/assembly";

export function main(): i32 {
  let acc: u64 = 0x9e3779b97f4a7c15;
  for (let i: u64 = 1; i <= 400; i++) {
    let a = new u128(i * 0x123456789abc + 7, i * 0x987654321 + 13);
    let b = new u128(i * 0xfedcba987 + 3, i * 0x13579bdf + 5);
    while (!b.isZero()) {
      const r = u128.rem(a, b);
      a = b;
      b = r;
    }
    acc = (acc ^ a.lo ^ a.hi) * 0x100000001b3;
  }
  return <i32>(<u32>(acc & 0x7fffffff));
}
