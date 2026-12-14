use serde::Deserialize;

const PAYLOAD: &str = include_str!("fixture.json");

#[derive(Deserialize)]
struct Timeline { statuses: Vec<Status> }
#[derive(Deserialize)]
struct Status {
    id: u64,
    lang: String,
    text: String,
    retweet_count: u32,
    favorite_count: u32,
    user: User,
    entities: Entities,
}
#[derive(Deserialize)]
struct User { screen_name: String, followers_count: u32, verified: bool }
#[derive(Deserialize)]
struct Entities { hashtags: Vec<String> }

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut acc: u32 = 2166136261;
    for _ in 0..4 {
        let tl: Timeline = serde_json::from_str(PAYLOAD).unwrap();
        for st in &tl.statuses {
            let v = (st.id as u32)
                .wrapping_add(st.retweet_count.wrapping_mul(7))
                .wrapping_add(st.favorite_count.wrapping_mul(3))
                .wrapping_add(st.user.followers_count)
                .wrapping_add(st.text.len() as u32)
                .wrapping_add(st.lang.len() as u32)
                .wrapping_add(st.user.screen_name.len() as u32)
                .wrapping_add(st.entities.hashtags.len() as u32)
                .wrapping_add(if st.user.verified { 17 } else { 0 });
            acc = (acc ^ v).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
