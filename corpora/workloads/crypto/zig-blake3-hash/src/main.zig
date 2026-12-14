const std = @import("std");

var data: [65536]u8 = undefined;

export fn main() i32 {
    var s: u32 = 0x13579bdf;
    for (&data) |*b| {
        s = s *% 1664525 +% 1013904223;
        b.* = @truncate(s >> 24);
    }
    var digest: [32]u8 = undefined;
    std.crypto.hash.Blake3.hash(&data, &digest, .{});
    var round: usize = 0;
    while (round < 3) : (round += 1) {
        var h = std.crypto.hash.Blake3.init(.{});
        h.update(&digest);
        h.update(&data);
        h.final(&digest);
    }
    const v = std.mem.readInt(u32, digest[0..4], .little);
    return @intCast(v & 0x7fffffff);
}
