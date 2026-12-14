const std = @import("std");

const User = struct {
    id: u64,
    screen_name: []const u8,
    followers: u32,
    verified: bool,
};
const Status = struct {
    id: u64,
    lang: []const u8,
    text: []const u8,
    retweets: u32,
    likes: u32,
    user: User,
};
const Timeline = struct {
    statuses: []const Status,
    count: u32,
};

var out_buf: [64 * 1024]u8 = undefined;

export fn main() i32 {
    const langs = [_][]const u8{ "en", "ja", "es", "de" };
    const names = [_][]const u8{ "alice", "bob", "carol", "dave", "erin", "frank", "grace", "heidi" };
    var statuses: [96]Status = undefined;
    for (&statuses, 0..) |*st, i| {
        st.* = .{
            .id = @as(u64, 1750000000000) + @as(u64, i) * 7919,
            .lang = langs[i % 4],
            .text = "Shipping pure Wasm 1.0 JSON serialization benchmark in Zig",
            .retweets = @intCast((i * 37 + 11) % 2400),
            .likes = @intCast((i * 89 + 23) % 9500),
            .user = .{
                .id = 10000 + i * 13,
                .screen_name = names[i % 8],
                .followers = @intCast((i * 197 + 500) % 250000),
                .verified = (i % 4 == 0),
            },
        };
    }
    const tl = Timeline{ .statuses = &statuses, .count = 96 };
    var acc: u32 = 2166136261;
    var iter: usize = 0;
    while (iter < 10) : (iter += 1) {
        var writer = std.Io.Writer.fixed(&out_buf);
        std.json.Stringify.value(tl, .{}, &writer) catch unreachable;
        for (writer.buffered()) |b| {
            acc = (acc ^ b) *% 16777619;
        }
    }
    return @intCast(acc & 0x7fffffff);
}
