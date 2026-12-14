const std = @import("std");

var raw_buf: [32768]u8 = undefined;
var comp_buf: [49152]u8 = undefined;
var dec_buf: [32768]u8 = undefined;
var head: [4096]i32 = undefined;

fn hash3(b: []const u8) usize {
    const v: u32 = (@as(u32, b[0]) << 16) | (@as(u32, b[1]) << 8) | b[2];
    return ((v *% 2654435761) >> 20) & 4095;
}

fn lzssCompress(src: []const u8, dst: []u8) usize {
    @memset(&head, -1);
    var ip: usize = 0;
    var op: usize = 0;
    while (ip < src.len) {
        const flag_pos = op;
        dst[op] = 0;
        op += 1;
        var bit: u3 = 0;
        while (ip < src.len) {
            var best_len: usize = 0;
            var best_dist: usize = 0;
            if (ip + 3 <= src.len) {
                const h = hash3(src[ip..]);
                const prev = head[h];
                head[h] = @intCast(ip);
                if (prev >= 0) {
                    const p: usize = @intCast(prev);
                    const dist = ip - p;
                    if (dist > 0 and dist <= 4095) {
                        var l: usize = 0;
                        const max_l = @min(@as(usize, 18), src.len - ip);
                        while (l < max_l and src[p + l] == src[ip + l]) : (l += 1) {}
                        if (l >= 3) {
                            best_len = l;
                            best_dist = dist;
                        }
                    }
                }
            }
            if (best_len >= 3) {
                dst[flag_pos] |= @as(u8, 1) << bit;
                const packed_val: u16 = @intCast((best_dist << 4) | (best_len - 3));
                dst[op] = @truncate(packed_val & 0xff);
                dst[op + 1] = @truncate(packed_val >> 8);
                op += 2;
                ip += best_len;
            } else {
                dst[op] = src[ip];
                op += 1;
                ip += 1;
            }
            if (bit == 7) break;
            bit += 1;
        }
    }
    return op;
}

fn lzssDecompress(src: []const u8, dst: []u8, expected_len: usize) usize {
    var ip: usize = 0;
    var op: usize = 0;
    while (ip < src.len and op < expected_len) {
        const flags = src[ip];
        ip += 1;
        var bit: u3 = 0;
        while (ip < src.len and op < expected_len) {
            if (((flags >> bit) & 1) != 0) {
                const packed_val: u16 = @as(u16, src[ip]) | (@as(u16, src[ip + 1]) << 8);
                ip += 2;
                const dist: usize = packed_val >> 4;
                const len: usize = (packed_val & 0xf) + 3;
                var k: usize = 0;
                while (k < len) : (k += 1) {
                    dst[op] = dst[op - dist];
                    op += 1;
                }
            } else {
                dst[op] = src[ip];
                ip += 1;
                op += 1;
            }
            if (bit == 7) break;
            bit += 1;
        }
    }
    return op;
}

export fn main() i32 {
    const phrase = "{\"id\":175000,\"user\":\"zig_dev\",\"tags\":[\"wasm\",\"mvp\",\"fast\"],\"likes\":420},";
    var i: usize = 0;
    while (i < raw_buf.len) : (i += 1) {
        raw_buf[i] = phrase[i % phrase.len] ^ @as(u8, @truncate((i / phrase.len) & 3));
    }
    var acc: u32 = 2166136261;
    var iter: usize = 0;
    while (iter < 10) : (iter += 1) {
        const clen = lzssCompress(&raw_buf, &comp_buf);
        const dlen = lzssDecompress(comp_buf[0..clen], &dec_buf, raw_buf.len);
        acc = (acc ^ @as(u32, @intCast(clen)) ^ @as(u32, @intCast(dlen)) ^ dec_buf[1234]) *% 16777619;
    }
    return @intCast(acc & 0x7fffffff);
}
