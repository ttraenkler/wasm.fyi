const std = @import("std");

const N = 1024;
var re: [N]f32 = undefined;
var im: [N]f32 = undefined;

fn fft(inverse: bool) void {
    var j: usize = 0;
    var i: usize = 1;
    while (i < N) : (i += 1) {
        var bit: usize = N >> 1;
        while ((j & bit) != 0) : (bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) {
            const tr = re[i]; re[i] = re[j]; re[j] = tr;
            const ti = im[i]; im[i] = im[j]; im[j] = ti;
        }
    }
    var len: usize = 2;
    while (len <= N) : (len <<= 1) {
        const sign: f32 = if (inverse) 2.0 else -2.0;
        const ang: f32 = sign * std.math.pi / @as(f32, @floatFromInt(len));
        const wlen_r = @cos(ang);
        const wlen_i = @sin(ang);
        var k: usize = 0;
        while (k < N) : (k += len) {
            var wr: f32 = 1.0;
            var wi: f32 = 0.0;
            var m: usize = 0;
            while (m < len / 2) : (m += 1) {
                const u_r = re[k + m];
                const u_i = im[k + m];
                const v_r = re[k + m + len / 2] * wr - im[k + m + len / 2] * wi;
                const v_i = re[k + m + len / 2] * wi + im[k + m + len / 2] * wr;
                re[k + m] = u_r + v_r;
                im[k + m] = u_i + v_i;
                re[k + m + len / 2] = u_r - v_r;
                im[k + m + len / 2] = u_i - v_i;
                const nwr = wr * wlen_r - wi * wlen_i;
                wi = wr * wlen_i + wi * wlen_r;
                wr = nwr;
            }
        }
    }
    if (inverse) {
        const inv_n: f32 = 1.0 / @as(f32, N);
        for (&re, &im) |*r, *ii| { r.* *= inv_n; ii.* *= inv_n; }
    }
}

export fn main() i32 {
    var energy: f64 = 0.0;
    var frame: usize = 0;
    while (frame < 16) : (frame += 1) {
        const f0: f32 = 0.05 + @as(f32, @floatFromInt(frame)) * 0.01;
        for (&re, &im, 0..) |*r, *ii, idx| {
            const t: f32 = @floatFromInt(idx);
            r.* = @sin(t * f0) + 0.5 * @cos(t * f0 * 3.0);
            ii.* = 0.0;
        }
        fft(false);
        // Apply 3-band spectral EQ
        for (&re, &im, 0..) |*r, *ii, bin| {
            const gain: f32 = if (bin < 64) 1.25 else if (bin < 256) 0.85 else 1.1;
            r.* *= gain;
            ii.* *= gain;
        }
        fft(true);
        for (re[0..128]) |r| energy += @abs(r);
    }
    return @intCast(@as(i64, @intFromFloat(energy * 1000.0)) & 0x7fffffff);
}
