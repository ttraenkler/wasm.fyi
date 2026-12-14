import { u256 } from "as-bignum/assembly";

export function main(): i32 {
  let a = new u256(0x123456789abcdef1, 0x0fedcba987654321, 0x1122334455667788, 0x99aabbccddeeff01);
  let b = new u256(0xfedcba9876543211, 0x13579bdf2468ace1, 0x2468ace113579bdf, 0x0102030405060708);
  const c = u256.fromU64(0x9e3779b97f4a7c15);
  for (let i = 0; i < 4000; i++) {
    const prod = u256.mul(a, b);
    const mixed = u256.xor(prod, u256.shr(prod, 67));
    a = b;
    b = u256.add(mixed, c);
  }
  return <i32>(<u32>(b.lo1 & 0x7fffffff));
}
