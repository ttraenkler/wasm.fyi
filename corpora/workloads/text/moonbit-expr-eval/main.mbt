enum Expr {
  Num(Int)
  Add(Expr, Expr)
  Sub(Expr, Expr)
  Mul(Expr, Expr)
  Div(Expr, Expr)
}

struct Parser {
  src : String
  mut pos : Int
}

fn Parser::peek(self : Parser) -> Int {
  if self.pos < self.src.length() { self.src.code_unit_at(self.pos).to_int() } else { 0 }
}

fn Parser::skip_ws(self : Parser) -> Unit {
  while self.peek() == 32 { self.pos = self.pos + 1 }
}

fn Parser::parse_atom(self : Parser) -> Expr {
  self.skip_ws()
  if self.peek() == 40 { // '('
    self.pos = self.pos + 1
    let e = self.parse_add()
    self.skip_ws()
    if self.peek() == 41 { self.pos = self.pos + 1 }
    e
  } else {
    let mut v = 0
    while self.peek() >= 48 && self.peek() <= 57 {
      v = v * 10 + (self.peek() - 48)
      self.pos = self.pos + 1
    }
    Num(v)
  }
}

fn Parser::parse_mul(self : Parser) -> Expr {
  let mut left = self.parse_atom()
  while true {
    self.skip_ws()
    let c = self.peek()
    if c == 42 { self.pos = self.pos + 1; left = Mul(left, self.parse_atom()) }
    else if c == 47 { self.pos = self.pos + 1; left = Div(left, self.parse_atom()) }
    else { break }
  }
  left
}

fn Parser::parse_add(self : Parser) -> Expr {
  let mut left = self.parse_mul()
  while true {
    self.skip_ws()
    let c = self.peek()
    if c == 43 { self.pos = self.pos + 1; left = Add(left, self.parse_mul()) }
    else if c == 45 { self.pos = self.pos + 1; left = Sub(left, self.parse_mul()) }
    else { break }
  }
  left
}

fn eval(e : Expr) -> Int {
  match e {
    Num(v) => v
    Add(a, b) => eval(a) + eval(b)
    Sub(a, b) => eval(a) - eval(b)
    Mul(a, b) => eval(a) * eval(b)
    Div(a, b) => {
      let d = eval(b)
      if d == 0 { 0 } else { eval(a) / d }
    }
  }
}

pub fn run() -> Int {
  let exprs = [
    "(12 + 34) * (56 - 19) + 1024 / (16 + 16) - 7 * 13",
    "((3 + 5) * 2 - 4) * ((9 + 11) / 5 + 17) + 99",
    "1000 - (23 * 17 + 45) + (8192 / 32) * (14 - 9)",
    "((19 + 23) * (31 - 12) + 77) / 3 + (41 * 19 - 200)",
  ]
  let mut acc : UInt = 2166136261U
  for iter = 0; iter < 200; iter = iter + 1 {
    for i = 0; i < exprs.length(); i = i + 1 {
      let p : Parser = { src: exprs[i], pos: 0 }
      let ast = p.parse_add()
      acc = (acc ^ eval(ast).reinterpret_as_uint()) * 16777619U
    }
  }
  (acc & 0x7fffffffU).reinterpret_as_int()
}
