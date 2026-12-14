const std = @import("std");

const DATA = @embedFile("fixture.csv");

export fn main() i32 {
    var acc: u32 = 2166136261;
    var iter: usize = 0;
    while (iter < 8) : (iter += 1) {
        var totals = [_]u64{ 0, 0, 0, 0 };
        var pos: usize = 0;
        while (pos < DATA.len and DATA[pos] != '\n') : (pos += 1) {}
        if (pos < DATA.len) pos += 1;
        while (pos < DATA.len) {
            var field: usize = 0;
            var region: usize = 0;
            var qty: u64 = 0;
            var price: u64 = 0;
            var note_len: u64 = 0;
            while (pos < DATA.len) {
                var in_quote = false;
                const start = pos;
                if (DATA[pos] == '"') { in_quote = true; pos += 1; }
                while (pos < DATA.len) : (pos += 1) {
                    const c = DATA[pos];
                    if (in_quote) { if (c == '"') in_quote = false; }
                    else if (c == ',' or c == '\n') break;
                }
                const tok = DATA[start..pos];
                switch (field) {
                    1 => region = if (tok[0] == 'u' and tok[3] == 'w') 0 else if (tok[0] == 'u') 1 else if (tok[0] == 'e') 2 else 3,
                    2 => qty = std.fmt.parseInt(u64, tok, 10) catch 0,
                    3 => price = std.fmt.parseInt(u64, tok, 10) catch 0,
                    4 => note_len = tok.len,
                    else => {},
                }
                field += 1;
                if (pos < DATA.len and DATA[pos] == ',') { pos += 1; }
                else { if (pos < DATA.len and DATA[pos] == '\n') pos += 1; break; }
            }
            totals[region] +%= qty *% price +% note_len;
        }
        for (totals) |t| acc = (acc ^ @as(u32, @truncate(t ^ (t >> 32)))) *% 16777619;
    }
    return @intCast(acc & 0x7fffffff);
}
