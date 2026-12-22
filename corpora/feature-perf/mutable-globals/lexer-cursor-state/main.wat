(module
  (memory 1)
  (global $pos (export "lexer_pos") (mut i32) (i32.const 0))
  (global $line (export "lexer_line") (mut i32) (i32.const 1))
  (global $col (export "lexer_col") (mut i32) (i32.const 1))
  (global $tokens (export "lexer_tokens") (mut i32) (i32.const 0))

  (func $advance (result i32)
    (local $ch i32)
    (local.set $ch (i32.load8_u (global.get $pos)))
    (global.set $pos (i32.add (global.get $pos) (i32.const 1)))
    (if (i32.eq (local.get $ch) (i32.const 10))
      (then
        (global.set $line (i32.add (global.get $line) (i32.const 1)))
        (global.set $col (i32.const 1)))
      (else
        (global.set $col (i32.add (global.get $col) (i32.const 1)))))
    (local.get $ch)
  )

  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $ch i32) (local $hash i32) (local $in_tok i32)
    ;; Fill 32768 bytes of deterministic pseudo-source text
    (local.set $x (i32.const 0x243f6a88))
    (loop $init
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (local.set $ch (i32.and (i32.shr_u (local.get $x) (i32.const 24)) (i32.const 31)))
      (i32.store8 (local.get $i)
        (select (i32.const 10)
          (select (i32.const 32) (i32.add (i32.const 97) (i32.rem_u (local.get $ch) (i32.const 26)))
            (i32.lt_u (local.get $ch) (i32.const 5)))
          (i32.eq (local.get $ch) (i32.const 0))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    ;; Lex 4 passes
    (local.set $i (i32.const 0))
    (local.set $hash (i32.const 2166136261))
    (loop $pass
      (global.set $pos (i32.const 0))
      (global.set $line (i32.const 1))
      (global.set $col (i32.const 1))
      (global.set $tokens (i32.const 0))
      (local.set $in_tok (i32.const 0))
      (loop $scan
        (local.set $ch (call $advance))
        (if (i32.ge_u (local.get $ch) (i32.const 97))
          (then
            (if (i32.eqz (local.get $in_tok))
              (then
                (global.set $tokens (i32.add (global.get $tokens) (i32.const 1)))
                (local.set $in_tok (i32.const 1))))
            (local.set $hash (i32.mul (i32.xor (local.get $hash) (local.get $ch)) (i32.const 16777619))))
          (else
            (local.set $in_tok (i32.const 0))))
        (br_if $scan (i32.lt_u (global.get $pos) (i32.const 32768)))
      )
      (local.set $hash (i32.xor (local.get $hash) (i32.add (global.get $tokens) (i32.shl (global.get $line) (i32.const 8)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $pass (i32.lt_u (local.get $i) (i32.const 4)))
    )
    (i32.xor (local.get $hash) (global.get $col))
  )
)
