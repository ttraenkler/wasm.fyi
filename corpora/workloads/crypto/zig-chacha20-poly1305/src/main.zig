const std = @import("std");
const Aead = std.crypto.aead.chacha_poly.ChaCha20Poly1305;

var msg: [8192]u8 = undefined;
var ct: [8192]u8 = undefined;
var pt: [8192]u8 = undefined;

export fn main() i32 {
    const key: [32]u8 = @splat(0x33);
    for (&msg, 0..) |*b, i| b.* = @truncate(i * 53 + 11);
    var acc: u32 = 2166136261;
    var i: u8 = 0;
    while (i < 16) : (i += 1) {
        const nonce = [_]u8{ i, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0, i };
        var tag: [16]u8 = undefined;
        Aead.encrypt(&ct, &tag, &msg, "wasm.fyi", nonce, key);
        Aead.decrypt(&pt, &ct, tag, "wasm.fyi", nonce, key) catch unreachable;
        acc = (acc ^ tag[0] ^ pt[123]) *% 16777619;
    }
    return @intCast(acc & 0x7fffffff);
}
