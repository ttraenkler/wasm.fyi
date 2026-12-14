const std = @import("std");

var src: [32768]u8 = undefined;
var enc: [45000]u8 = undefined;
var dec: [32768]u8 = undefined;

export fn main() i32 {
    var s: u32 = 0x9e3779b9;
    for (&src) |*b| {
        s = s *% 1664525 +% 1013904223;
        b.* = @truncate(s >> 24);
    }
    const encoder = std.base64.url_safe_no_pad.Encoder;
    const decoder = std.base64.url_safe_no_pad.Decoder;
    var acc: u32 = 2166136261;
    var iter: usize = 0;
    while (iter < 24) : (iter += 1) {
        const e = encoder.encode(&enc, &src);
        decoder.decode(&dec, e) catch unreachable;
        acc = (acc ^ @as(u32, @intCast(e.len)) ^ dec[0] ^ dec[dec.len - 1]) *% 16777619;
    }
    return @intCast(acc & 0x7fffffff);
}
