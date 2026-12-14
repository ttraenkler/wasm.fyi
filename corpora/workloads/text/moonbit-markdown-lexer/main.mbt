const SAMPLE : String = "# Title\n\nParagraph with **bold**, *italic*, `code_span`, and [link](https://wasm.fyi).\n\n- item one\n- item two with **strong**\n> blockquote line\n\n"

pub fn run() -> Int {
  let n = SAMPLE.length()
  let mut acc : UInt = 2166136261U
  for iter = 0; iter < 600; iter = iter + 1 {
    let mut i = 0
    let mut headings = 0
    let mut bolds = 0
    let mut codes = 0
    let mut links = 0
    let mut words = 0
    let mut in_word = false
    while i < n {
      let c = SAMPLE.code_unit_at(i).to_int()
      if c == 35 && (i == 0 || SAMPLE.code_unit_at(i - 1).to_int() == 10) {
        headings = headings + 1
      } else if c == 42 && i + 1 < n && SAMPLE.code_unit_at(i + 1).to_int() == 42 {
        bolds = bolds + 1
        i = i + 1
      } else if c == 96 {
        codes = codes + 1
      } else if c == 91 {
        links = links + 1
      }
      if (c >= 65 && c <= 90) || (c >= 97 && c <= 122) || (c >= 48 && c <= 57) {
        if !in_word { words = words + 1; in_word = true }
      } else {
        in_word = false
      }
      i = i + 1
    }
    acc = (acc ^ (headings * 31 + bolds * 17 + codes * 13 + links * 7 + words).reinterpret_as_uint()) * 16777619U
  }
  (acc & 0x7fffffffU).reinterpret_as_int()
}
