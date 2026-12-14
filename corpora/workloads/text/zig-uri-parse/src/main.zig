const std = @import("std");

export fn main() i32 {
    const urls = [_][]const u8{
        "https://cdn.wasm.fyi:443/v2/bench/mod_01.wasm?lang=zig&tier=fast#sec1",
        "http://api.example.com/users/42/timeline?limit=50&cursor=abc%20def",
        "wss://stream.edge.io:8443/ws/telemetry?region=us-west&v=3",
        "https://user:pass@registry.dev/packages/@wasm/core-1.0.tgz?sha=9f8e7d",
    };
    var acc: u32 = 2166136261;
    var i: usize = 0;
    while (i < 4000) : (i += 1) {
        const u = std.Uri.parse(urls[i % urls.len]) catch unreachable;
        const hlen: u32 = if (u.host) |h| @intCast(h.percent_encoded.len) else 0;
        const plen: u32 = @intCast(u.path.percent_encoded.len);
        const qlen: u32 = if (u.query) |q| @intCast(q.percent_encoded.len) else 0;
        const port: u32 = u.port orelse 0;
        acc = (acc ^ hlen ^ (plen << 4) ^ (qlen << 8) ^ port) *% 16777619;
    }
    return @intCast(acc & 0x7fffffff);
}
