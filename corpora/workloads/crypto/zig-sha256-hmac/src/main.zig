const std = @import("std");
const Hmac = std.crypto.auth.hmac.sha2.HmacSha256;
const Sha256 = std.crypto.hash.sha2.Sha256;

var buf: [4096]u8 = undefined;

export fn main() i32 {
    for (&buf, 0..) |*b, i| b.* = @truncate(i * 73 + 19);
    var key: [32]u8 = @splat(0x42);
    var round: u8 = 0;
    while (round < 32) : (round += 1) {
        var tag: [32]u8 = undefined;
        var mac = Hmac.init(&key);
        mac.update(&buf);
        mac.update(&[_]u8{round});
        mac.final(&tag);
        Sha256.hash(&tag, &key, .{});
    }
    const v = std.mem.readInt(u32, key[0..4], .little);
    return @intCast(v & 0x7fffffff);
}
