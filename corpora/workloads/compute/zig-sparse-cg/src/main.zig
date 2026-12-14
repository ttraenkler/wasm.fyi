const G = 48;
const N = G * G;

var row_ptr: [N + 1]u32 = undefined;
var col_idx: [N * 5]u32 = undefined;
var vals: [N * 5]f64 = undefined;
var x: [N]f64 = undefined;
var b: [N]f64 = undefined;
var r: [N]f64 = undefined;
var p: [N]f64 = undefined;
var ap: [N]f64 = undefined;

export fn main() i32 {
    // Build 5-point 2D Laplacian in CSR
    var nnz: u32 = 0;
    for (0..G) |gy| {
        for (0..G) |gx| {
            const row = gy * G + gx;
            row_ptr[row] = nnz;
            if (gy > 0) { col_idx[nnz] = @intCast(row - G); vals[nnz] = -1.0; nnz += 1; }
            if (gx > 0) { col_idx[nnz] = @intCast(row - 1); vals[nnz] = -1.0; nnz += 1; }
            col_idx[nnz] = @intCast(row); vals[nnz] = 4.01; nnz += 1;
            if (gx + 1 < G) { col_idx[nnz] = @intCast(row + 1); vals[nnz] = -1.0; nnz += 1; }
            if (gy + 1 < G) { col_idx[nnz] = @intCast(row + G); vals[nnz] = -1.0; nnz += 1; }
            x[row] = 0.0;
            b[row] = @as(f64, @floatFromInt((row * 17) % 97)) * 0.01;
            r[row] = b[row];
            p[row] = b[row];
        }
    }
    row_ptr[N] = nnz;

    var rsold: f64 = 0.0;
    for (r) |rv| rsold += rv * rv;

    var iter: usize = 0;
    while (iter < 60) : (iter += 1) {
        for (0..N) |i| {
            var s: f64 = 0.0;
            var k = row_ptr[i];
            const end = row_ptr[i + 1];
            while (k < end) : (k += 1) {
                s += vals[k] * p[col_idx[k]];
            }
            ap[i] = s;
        }
        var pap: f64 = 0.0;
        for (0..N) |i| pap += p[i] * ap[i];
        const alpha = rsold / pap;
        var rsnew: f64 = 0.0;
        for (0..N) |i| {
            x[i] += alpha * p[i];
            r[i] -= alpha * ap[i];
            rsnew += r[i] * r[i];
        }
        const beta = rsnew / rsold;
        for (0..N) |i| p[i] = r[i] + beta * p[i];
        rsold = rsnew;
    }

    var sum: f64 = 0.0;
    for (x) |xv| sum += xv;
    return @intCast(@as(i64, @intFromFloat(sum * 10000.0)) & 0x7fffffff);
}
