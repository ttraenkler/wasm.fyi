priv enum Tree {
  Empty
  Node(Int, Int, Tree, Tree)
}

fn insert(t : Tree, k : Int, v : Int) -> Tree {
  match t {
    Empty => Node(k, v, Empty, Empty)
    Node(nk, nv, l, r) =>
      if k < nk { Node(nk, nv, insert(l, k, v), r) }
      else if k > nk { Node(nk, nv, l, insert(r, k, v)) }
      else { Node(k, v, l, r) }
  }
}

fn lookup(t : Tree, k : Int) -> Int {
  let mut cur = t
  while true {
    match cur {
      Empty => return 0
      Node(nk, nv, l, r) =>
        if k == nk { return nv }
        else if k < nk { cur = l }
        else { cur = r }
    }
  }
  0
}

pub fn run() -> Int {
  let mut acc = 2166136261U
  for iter = 0; iter < 4; iter = iter + 1 {
    let mut tree : Tree = Empty
    let mut s = 0x12345678U + iter.reinterpret_as_uint()
    for i = 0; i < 600; i = i + 1 {
      s = s * 1664525U + 1013904223U
      tree = insert(tree, (s >> 1).reinterpret_as_int(), i * 7 + 3)
    }
    s = 0x12345678U + iter.reinterpret_as_uint()
    for i = 0; i < 600; i = i + 1 {
      s = s * 1664525U + 1013904223U
      acc = (acc ^ lookup(tree, (s >> 1).reinterpret_as_int()).reinterpret_as_uint()) * 16777619U
    }
  }
  (acc & 0x7fffffffU).reinterpret_as_int()
}
