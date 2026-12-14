const std = @import("std");
const Ed25519 = std.crypto.sign.Ed25519;

export fn main() i32 {
    var acc: u32 = 2166136261;
    var i: u8 = 0;
    while (i < 6) : (i += 1) {
        var seed: [32]u8 = undefined;
        for (&seed, 0..) |*b, j| b.* = i *% 31 +% @as(u8, @truncate(j));
        const kp = Ed25519.KeyPair.generateDeterministic(seed) catch unreachable;
        const msg: [64]u8 = @splat(i);
        const sig = kp.sign(&msg, null) catch unreachable;
        sig.verify(&msg, kp.public_key) catch unreachable;
        const sb = sig.toBytes();
        acc = (acc ^ std.mem.readInt(u32, sb[0..4], .little)) *% 16777619;
    }
    return @intCast(acc & 0x7fffffff);
}
