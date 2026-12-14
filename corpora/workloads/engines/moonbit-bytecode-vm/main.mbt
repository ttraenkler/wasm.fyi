pub fn run() -> Int {
  let code : Array[Int] = [
    1, 50000, 3, 0,
    1, 0, 3, 1,
    2, 0, 2, 0, 6,
    2, 0, 1, 17, 6,
    7,
    2, 1, 4, 3, 1,
    2, 0, 1, 1, 5, 3, 0,
    2, 0, 8, 8,
    0
  ]
  let stack : Array[Int] = [0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]
  let regs : Array[Int] = [0,0,0,0,0,0,0,0]
  let mut pc = 0
  let mut sp = 0
  while true {
    let op = code[pc]
    pc = pc + 1
    if op == 0 { break }
    else if op == 1 { stack[sp] = code[pc]; sp = sp + 1; pc = pc + 1 }
    else if op == 2 { stack[sp] = regs[code[pc]]; sp = sp + 1; pc = pc + 1 }
    else if op == 3 { sp = sp - 1; regs[code[pc]] = stack[sp]; pc = pc + 1 }
    else if op == 4 { sp = sp - 1; stack[sp - 1] = stack[sp - 1] + stack[sp] }
    else if op == 5 { sp = sp - 1; stack[sp - 1] = stack[sp - 1] - stack[sp] }
    else if op == 6 { sp = sp - 1; stack[sp - 1] = stack[sp - 1] * stack[sp] }
    else if op == 7 { sp = sp - 1; stack[sp - 1] = stack[sp - 1] ^ stack[sp] }
    else if op == 8 {
      let target = code[pc]; pc = pc + 1
      sp = sp - 1
      if stack[sp] != 0 { pc = target }
    }
  }
  regs[1] & 0x7fffffff
}
