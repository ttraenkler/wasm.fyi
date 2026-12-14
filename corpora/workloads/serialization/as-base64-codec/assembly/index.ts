import { encode, decode } from "as-base64/assembly";

let src: Uint8Array | null = null;

export function main(): i32 {
  if (src === null) {
    const buf = new Uint8Array(16384);
    let s: u32 = 0x9e3779b9;
    for (let i = 0; i < 16384; i++) {
      s = s * 1664525 + 1013904223;
      buf[i] = <u8>(s >>> 24);
    }
    src = buf;
  }
  const input = changetype<Uint8Array>(src);
  let acc: u32 = 2166136261;
  for (let iter = 0; iter < 12; iter++) {
    const enc = encode(input);
    const dec = decode(enc);
    acc = (acc ^ <u32>enc.length ^ dec[0] ^ dec[dec.length - 1]) * 16777619;
  }
  return <i32>(acc & 0x7fffffff);
}
