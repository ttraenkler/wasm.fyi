(module
  (memory 1)
  (data $tile
    "\01\02\03\04\05\06\07\08\11\12\13\14\15\16\17\18"
    "\21\22\23\24\25\26\27\28\31\32\33\34\35\36\37\38"
    "\41\42\43\44\45\46\47\48\51\52\53\54\55\56\57\58"
    "\61\62\63\64\65\66\67\68\71\72\73\74\75\76\77\78")
  (func (export "run") (result i32)
    (local $i i32) (local $dst i32) (local $src i32) (local $len i32) (local $chk i32)
    (loop $L
      (local.set $dst (i32.and (i32.mul (local.get $i) (i32.const 37)) (i32.const 32703)))
      (local.set $src (i32.and (local.get $i) (i32.const 31)))
      (local.set $len (i32.sub (i32.const 64) (local.get $src)))
      (memory.init $tile (local.get $dst) (local.get $src) (local.get $len))
      (local.set $chk (i32.add (local.get $chk) (i32.load (local.get $dst))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 50000)))
    )
    (local.get $chk)
  )
)
