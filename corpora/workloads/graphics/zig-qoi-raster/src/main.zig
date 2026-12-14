const std = @import("std");

const W = 128;
const H = 128;
var pixels: [W * H * 4]u8 = undefined;
var encoded: [W * H * 5 + 32]u8 = undefined;
var decoded: [W * H * 4]u8 = undefined;

fn qoiHash(r: u8, g: u8, b: u8, a: u8) usize {
    return (@as(usize, r) * 3 + @as(usize, g) * 5 + @as(usize, b) * 7 + @as(usize, a) * 11) & 63;
}

fn qoiEncode(src: []const u8, dst: []u8) usize {
    var index: [64][4]u8 = @splat(.{ 0, 0, 0, 0 });
    var px = [4]u8{ 0, 0, 0, 255 };
    var run: u8 = 0;
    var op: usize = 0;
    var p: usize = 0;
    while (p < src.len) : (p += 4) {
        const cur = [4]u8{ src[p], src[p + 1], src[p + 2], src[p + 3] };
        if (std.mem.eql(u8, &cur, &px)) {
            run += 1;
            if (run == 62 or p + 4 == src.len) {
                dst[op] = 0xc0 | (run - 1);
                op += 1;
                run = 0;
            }
        } else {
            if (run > 0) {
                dst[op] = 0xc0 | (run - 1);
                op += 1;
                run = 0;
            }
            const h = qoiHash(cur[0], cur[1], cur[2], cur[3]);
            if (std.mem.eql(u8, &index[h], &cur)) {
                dst[op] = @intCast(h);
                op += 1;
            } else {
                index[h] = cur;
                if (cur[3] == px[3]) {
                    const vr: i8 = @bitCast(cur[0] -% px[0]);
                    const vg: i8 = @bitCast(cur[1] -% px[1]);
                    const vb: i8 = @bitCast(cur[2] -% px[2]);
                    if (vr >= -2 and vr <= 1 and vg >= -2 and vg <= 1 and vb >= -2 and vb <= 1) {
                        dst[op] = 0x40 | (@as(u8, @intCast(vr + 2)) << 4) | (@as(u8, @intCast(vg + 2)) << 2) | @as(u8, @intCast(vb + 2));
                        op += 1;
                    } else {
                        dst[op] = 0xfe;
                        dst[op + 1] = cur[0];
                        dst[op + 2] = cur[1];
                        dst[op + 3] = cur[2];
                        op += 4;
                    }
                } else {
                    dst[op] = 0xff;
                    dst[op + 1] = cur[0];
                    dst[op + 2] = cur[1];
                    dst[op + 3] = cur[2];
                    dst[op + 4] = cur[3];
                    op += 5;
                }
            }
            px = cur;
        }
    }
    return op;
}

fn qoiDecode(src: []const u8, dst: []u8) void {
    var index: [64][4]u8 = @splat(.{ 0, 0, 0, 0 });
    var px = [4]u8{ 0, 0, 0, 255 };
    var ip: usize = 0;
    var run: u8 = 0;
    var p: usize = 0;
    while (p < dst.len) : (p += 4) {
        if (run > 0) {
            run -= 1;
        } else if (ip < src.len) {
            const b1 = src[ip];
            ip += 1;
            if (b1 == 0xfe) {
                px[0] = src[ip]; px[1] = src[ip + 1]; px[2] = src[ip + 2];
                ip += 3;
            } else if (b1 == 0xff) {
                px[0] = src[ip]; px[1] = src[ip + 1]; px[2] = src[ip + 2]; px[3] = src[ip + 3];
                ip += 4;
            } else if ((b1 & 0xc0) == 0x00) {
                px = index[b1];
            } else if ((b1 & 0xc0) == 0x40) {
                px[0] +%= @as(u8, ((b1 >> 4) & 3)) -% 2;
                px[1] +%= @as(u8, ((b1 >> 2) & 3)) -% 2;
                px[2] +%= @as(u8, (b1 & 3)) -% 2;
            } else if ((b1 & 0xc0) == 0xc0) {
                run = b1 & 0x3f;
            }
            index[qoiHash(px[0], px[1], px[2], px[3])] = px;
        }
        dst[p] = px[0]; dst[p + 1] = px[1]; dst[p + 2] = px[2]; dst[p + 3] = px[3];
    }
}

export fn main() i32 {
    var y: usize = 0;
    while (y < H) : (y += 1) {
        var x: usize = 0;
        while (x < W) : (x += 1) {
            const idx = (y * W + x) * 4;
            pixels[idx] = @truncate((x >> 2) * 8);
            pixels[idx + 1] = @truncate((y >> 2) * 8);
            pixels[idx + 2] = @truncate(((x ^ y) >> 3) * 16);
            pixels[idx + 3] = 255;
        }
    }
    var acc: u32 = 2166136261;
    var iter: usize = 0;
    while (iter < 12) : (iter += 1) {
        const clen = qoiEncode(&pixels, &encoded);
        qoiDecode(encoded[0..clen], &decoded);
        acc = (acc ^ @as(u32, @intCast(clen)) ^ decoded[1000] ^ decoded[decoded.len - 4]) *% 16777619;
    }
    return @intCast(acc & 0x7fffffff);
}
