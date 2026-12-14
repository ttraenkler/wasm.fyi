const std = @import("std");

var raw_buf: [24576]u8 = undefined;
var bit_buf: [32768]u8 = undefined;
var dec_buf: [24576]u8 = undefined;

const Node = struct {
    freq: u32,
    left: i16,
    right: i16,
    sym: u8,
};

export fn main() i32 {
    const sample = "The quick brown fox jumps over the lazy dog. WebAssembly 1.0 MVP benchmark! ";
    for (&raw_buf, 0..) |*b, i| {
        b.* = sample[(i + (i / 137)) % sample.len];
    }
    var acc: u32 = 2166136261;
    var iter: usize = 0;
    while (iter < 10) : (iter += 1) {
        var freq: [256]u32 = @splat(0);
        for (raw_buf) |b| freq[b] += 1;

        var nodes: [512]Node = undefined;
        var active: [256]u16 = undefined;
        var n_nodes: u16 = 0;
        var n_active: usize = 0;
        for (freq, 0..) |f, sym| {
            if (f > 0) {
                nodes[n_nodes] = .{ .freq = f, .left = -1, .right = -1, .sym = @intCast(sym) };
                active[n_active] = n_nodes;
                n_nodes += 1;
                n_active += 1;
            }
        }
        while (n_active > 1) {
            var m1: usize = 0;
            var m2: usize = 1;
            if (nodes[active[m2]].freq < nodes[active[m1]].freq) {
                const t = m1; m1 = m2; m2 = t;
            }
            var j: usize = 2;
            while (j < n_active) : (j += 1) {
                const fj = nodes[active[j]].freq;
                if (fj < nodes[active[m1]].freq) {
                    m2 = m1; m1 = j;
                } else if (fj < nodes[active[m2]].freq) {
                    m2 = j;
                }
            }
            const a = active[m1];
            const b = active[m2];
            nodes[n_nodes] = .{ .freq = nodes[a].freq + nodes[b].freq, .left = @intCast(a), .right = @intCast(b), .sym = 0 };
            active[m1] = n_nodes;
            active[m2] = active[n_active - 1];
            n_nodes += 1;
            n_active -= 1;
        }
        const root = active[0];
        var codes: [256]u32 = @splat(0);
        var lens: [256]u5 = @splat(0);
        var stack_node: [64]u16 = undefined;
        var stack_code: [64]u32 = undefined;
        var stack_len: [64]u5 = undefined;
        var sp: usize = 1;
        stack_node[0] = root;
        stack_code[0] = 0;
        stack_len[0] = 0;
        while (sp > 0) {
            sp -= 1;
            const u = stack_node[sp];
            const c = stack_code[sp];
            const l = stack_len[sp];
            if (nodes[u].left < 0) {
                codes[nodes[u].sym] = c;
                lens[nodes[u].sym] = l;
            } else {
                stack_node[sp] = @intCast(nodes[u].left);
                stack_code[sp] = c << 1;
                stack_len[sp] = l + 1;
                sp += 1;
                stack_node[sp] = @intCast(nodes[u].right);
                stack_code[sp] = (c << 1) | 1;
                stack_len[sp] = l + 1;
                sp += 1;
            }
        }
        // Encode
        var bit_pos: usize = 0;
        var cur_byte: u8 = 0;
        var op: usize = 0;
        for (raw_buf) |b| {
            const c = codes[b];
            const l = lens[b];
            var k: usize = l;
            while (k > 0) {
                k -= 1;
                cur_byte = (cur_byte << 1) | @as(u8, @truncate((c >> @intCast(k)) & 1));
                bit_pos += 1;
                if ((bit_pos & 7) == 0) {
                    bit_buf[op] = cur_byte;
                    op += 1;
                    cur_byte = 0;
                }
            }
        }
        if ((bit_pos & 7) != 0) {
            bit_buf[op] = cur_byte << @intCast(8 - (bit_pos & 7));
            op += 1;
        }
        // Decode
        var u: u16 = root;
        var dp: usize = 0;
        var bi: usize = 0;
        while (bi < bit_pos) : (bi += 1) {
            const bit = (bit_buf[bi >> 3] >> @intCast(7 - (bi & 7))) & 1;
            u = @intCast(if (bit == 0) nodes[u].left else nodes[u].right);
            if (nodes[u].left < 0) {
                dec_buf[dp] = nodes[u].sym;
                dp += 1;
                u = root;
            }
        }
        acc = (acc ^ @as(u32, @intCast(op)) ^ @as(u32, @intCast(dp)) ^ dec_buf[dp - 1]) *% 16777619;
    }
    return @intCast(acc & 0x7fffffff);
}
