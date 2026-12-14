use nom::{
    bytes::complete::{tag, take_while1},
    character::complete::{char, digit1, space1},
    combinator::map_res,
    sequence::{preceded, separated_pair, tuple},
    IResult,
};

fn parse_u32(i: &str) -> IResult<&str, u32> {
    map_res(digit1, str::parse::<u32>)(i)
}

fn parse_ident(i: &str) -> IResult<&str, &str> {
    take_while1(|c: char| c.is_ascii_alphanumeric() || c == '_' || c == '-' || c == '/')(i)
}

fn parse_line(i: &str) -> IResult<&str, (u32, &str, u32, u32)> {
    let (i, ts) = preceded(tag("ts="), parse_u32)(i)?;
    let (i, _) = space1(i)?;
    let (i, (_, path)) = separated_pair(tag("path"), char('='), parse_ident)(i)?;
    let (i, _) = space1(i)?;
    let (i, status) = preceded(tag("status="), parse_u32)(i)?;
    let (i, _) = space1(i)?;
    let (i, (dur, _)) = tuple((preceded(tag("us="), parse_u32), tag(" ok")))(i)?;
    Ok((i, (ts, path, status, dur)))
}

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut lines = Vec::with_capacity(1200);
    for i in 0..1200u32 {
        lines.push(format!("ts={} path=/svc/v1/item_{} status={} us={} ok", 1700000 + i * 11, i % 64, 200 + (i % 5), (i * 37) % 9000));
    }
    let mut acc: u32 = 2166136261;
    for _ in 0..5 {
        for l in &lines {
            let (_, (ts, path, status, dur)) = parse_line(l).unwrap();
            acc = (acc ^ ts ^ (path.len() as u32) ^ status ^ dur).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
