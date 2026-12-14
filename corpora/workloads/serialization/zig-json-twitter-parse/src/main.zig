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
    statuses: []Status,
    count: u32,
};

const PAYLOAD = @embedFile("fixture.json");
var arena_buf: [2 * 1024 * 1024]u8 = undefined;

export fn main() i32 {
    var acc: u32 = 2166136261;
    var iter: usize = 0;
    while (iter < 6) : (iter += 1) {
        var fba = std.heap.FixedBufferAllocator.init(&arena_buf);
        const parsed = std.json.parseFromSlice(Timeline, fba.allocator(), PAYLOAD, .{}) catch unreachable;
        for (parsed.value.statuses) |st| {
            const v: u32 = @as(u32, @truncate(st.id)) +% st.retweets *% 7 +% st.likes *% 3 +% st.user.followers +%
                @as(u32, @intCast(st.text.len + st.lang.len + st.user.screen_name.len)) +%
                @as(u32, if (st.user.verified) 17 else 0);
            acc = (acc ^ v) *% 16777619;
        }
    }
    return @intCast(acc & 0x7fffffff);
}
