use quick_xml::events::Event;
use quick_xml::reader::Reader;

const XML: &str = include_str!("fixture.xml");

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut acc: u32 = 2166136261;
    for _ in 0..4 {
        let mut reader = Reader::from_str(XML);
        let mut buf = Vec::new();
        loop {
            match reader.read_event_into(&mut buf) {
                Ok(Event::Start(e)) => {
                    acc = (acc ^ (e.name().as_ref().len() as u32)).wrapping_mul(16777619);
                    for a in e.attributes().flatten() {
                        acc = (acc ^ (a.value.len() as u32)).wrapping_mul(16777619);
                    }
                }
                Ok(Event::Text(e)) => {
                    acc = (acc ^ (e.len() as u32)).wrapping_mul(16777619);
                }
                Ok(Event::Eof) => break,
                _ => {}
            }
            buf.clear();
        }
    }
    (acc & 0x7fffffff) as i32
}
