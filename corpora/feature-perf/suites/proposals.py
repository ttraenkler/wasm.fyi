"""
Active WebAssembly proposal feature performance workloads (4 features, 16 workloads):
  - threads (5)
  - wide-arithmetic (4)
  - custom-page-sizes (3)
  - stack-switching (4)
"""

WORKLOADS = [
    # ══════════════════════════════════════════════════════════════════════
    # 16. threads (5 workloads — single-threaded atomic instruction perf)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "threads",
        "case": "atomic-rmw-add-throughput",
        "name": "Atomic i32/i64 RMW Add Throughput",
        "kind": "instruction-stress",
        "description": "Tight loop executing i32.atomic.rmw.add and i64.atomic.rmw.add on shared memory to measure uncontended atomic RMW latency.",
        "validate_features": "threads",
        "spec_ops": ["shared memory", "i32.atomic.rmw.add", "i64.atomic.rmw.add"],
        "wat": r"""(module
  (memory 1 1 shared)
  (func (export "run") (result i32)
    (local $i i32) (local $acc i32)
    (i32.atomic.store (i32.const 0) (i32.const 0))
    (i64.atomic.store (i32.const 64) (i64.const 0))
    (loop $L
      (local.set $acc (i32.xor (local.get $acc) (i32.atomic.rmw.add (i32.const 0) (i32.add (local.get $i) (i32.const 1)))))
      (drop (i64.atomic.rmw.add (i32.const 64) (i64.extend_i32_u (local.get $i))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 60000)))
    )
    (i32.xor (local.get $acc) (i32.wrap_i64 (i64.atomic.load (i32.const 64))))
  )
)""",
    },
    {
        "feature": "threads",
        "case": "atomic-cmpxchg-cas-loop",
        "name": "Lock-Free Compare-And-Swap (CAS) Loop",
        "kind": "real-world-kernel",
        "description": "Lock-free atomic state update loop using i32.atomic.rmw.cmpxchg and i64.atomic.rmw.cmpxchg.",
        "validate_features": "threads",
        "spec_ops": ["i32.atomic.rmw.cmpxchg", "i64.atomic.rmw.cmpxchg"],
        "wat": r"""(module
  (memory 1 1 shared)
  (func (export "run") (result i32)
    (local $i i32) (local $old32 i32) (local $new32 i32) (local $old64 i64) (local $new64 i64)
    (i32.atomic.store (i32.const 0) (i32.const 1))
    (i64.atomic.store (i32.const 64) (i64.const 1))
    (loop $L
      ;; i32 CAS update
      (loop $cas32
        (local.set $old32 (i32.atomic.load (i32.const 0)))
        (local.set $new32 (i32.xor (i32.mul (local.get $old32) (i32.const 1664525)) (local.get $i)))
        (br_if $cas32 (i32.ne (i32.atomic.rmw.cmpxchg (i32.const 0) (local.get $old32) (local.get $new32)) (local.get $old32)))
      )
      ;; i64 CAS update
      (loop $cas64
        (local.set $old64 (i64.atomic.load (i32.const 64)))
        (local.set $new64 (i64.add (local.get $old64) (i64.extend_i32_u (local.get $new32))))
        (br_if $cas64 (i64.ne (i64.atomic.rmw.cmpxchg (i32.const 64) (local.get $old64) (local.get $new64)) (local.get $old64)))
      )
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 45000)))
    )
    (i32.xor (i32.atomic.load (i32.const 0)) (i32.wrap_i64 (i64.atomic.load (i32.const 64))))
  )
)""",
    },
    {
        "feature": "threads",
        "case": "atomic-load-store-seqcst",
        "name": "SeqCst Atomic Load/Store & Fence Overhead",
        "kind": "instruction-stress",
        "description": "Sequentially-consistent i32.atomic.load, i32.atomic.store, and atomic.fence across a 4 KiB shared ring.",
        "validate_features": "threads",
        "spec_ops": ["i32.atomic.load", "i32.atomic.store", "atomic.fence"],
        "wat": r"""(module
  (memory 1 1 shared)
  (func (export "run") (result i32)
    (local $i i32) (local $off i32) (local $v i32) (local $acc i32)
    (loop $init
      (i32.atomic.store (local.get $i) (i32.add (local.get $i) (i32.const 7)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 4096)))
    )
    (local.set $i (i32.const 0))
    (loop $L
      (local.set $off (i32.and (i32.shl (local.get $i) (i32.const 2)) (i32.const 4092)))
      (local.set $v (i32.atomic.load (local.get $off)))
      (i32.atomic.store (local.get $off) (i32.xor (i32.add (local.get $v) (local.get $i)) (i32.const 0x55aa)))
      (if (i32.eqz (i32.and (local.get $i) (i32.const 15)))
        (then (atomic.fence)))
      (local.set $acc (i32.xor (local.get $acc) (local.get $v)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 350000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "threads",
        "case": "atomic-spinlock-queue",
        "name": "Atomic Spinlock-Guarded Ring Queue",
        "kind": "real-world-kernel",
        "description": "Acquires/releases an atomic xchg spinlock guarding push/pop on a shared-memory ring buffer 50k times.",
        "validate_features": "threads",
        "spec_ops": ["i32.atomic.rmw.xchg", "i32.atomic.store", "i32.atomic.load"],
        "wat": r"""(module
  (memory 1 1 shared)
  ;; addr 0: lock, addr 4: head, addr 8: tail, addr 64..1088: 256-entry ring
  (func $lock
    (loop $spin
      (br_if $spin (i32.atomic.rmw.xchg (i32.const 0) (i32.const 1)))
    )
  )
  (func $unlock
    (i32.atomic.store (i32.const 0) (i32.const 0))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $idx i32) (local $val i32) (local $acc i32)
    (i32.atomic.store (i32.const 0) (i32.const 0))
    (i32.atomic.store (i32.const 4) (i32.const 0))
    (i32.atomic.store (i32.const 8) (i32.const 0))
    (loop $L
      ;; Push
      (call $lock)
      (local.set $idx (i32.and (i32.load (i32.const 8)) (i32.const 255)))
      (i32.store (i32.add (i32.const 64) (i32.shl (local.get $idx) (i32.const 2))) (i32.mul (local.get $i) (i32.const 2654435761)))
      (i32.store (i32.const 8) (i32.add (i32.load (i32.const 8)) (i32.const 1)))
      (call $unlock)
      ;; Pop
      (call $lock)
      (local.set $idx (i32.and (i32.load (i32.const 4)) (i32.const 255)))
      (local.set $val (i32.load (i32.add (i32.const 64) (i32.shl (local.get $idx) (i32.const 2)))))
      (i32.store (i32.const 4) (i32.add (i32.load (i32.const 4)) (i32.const 1)))
      (call $unlock)
      (local.set $acc (i32.xor (i32.rotl (local.get $acc) (i32.const 1)) (local.get $val)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 120000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "threads",
        "case": "atomic-bitmap-bitset",
        "name": "Atomic Bitset Set/Clear/Toggle (rmw.or/and/xor)",
        "kind": "real-world-kernel",
        "description": "Concurrent-safe 32,768-bit bitmap toggling bits via i32.atomic.rmw.or, i32.atomic.rmw.and, and i32.atomic.rmw.xor.",
        "validate_features": "threads",
        "spec_ops": ["i32.atomic.rmw.or", "i32.atomic.rmw.and", "i32.atomic.rmw.xor"],
        "wat": r"""(module
  (memory 1 1 shared)
  (func (export "run") (result i32)
    (local $i i32) (local $word i32) (local $bit i32) (local $acc i32)
    (loop $clear
      (i32.atomic.store (local.get $i) (i32.const 0))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $clear (i32.lt_u (local.get $i) (i32.const 4096)))
    )
    (local.set $i (i32.const 0))
    (loop $L
      (local.set $word (i32.and (i32.shl (i32.mul (local.get $i) (i32.const 13)) (i32.const 2)) (i32.const 4092)))
      (local.set $bit (i32.shl (i32.const 1) (i32.and (local.get $i) (i32.const 31))))
      (local.set $acc (i32.xor (local.get $acc) (i32.atomic.rmw.or (local.get $word) (local.get $bit))))
      (local.set $acc (i32.add (local.get $acc) (i32.atomic.rmw.xor (local.get $word) (i32.rotl (local.get $bit) (i32.const 7)))))
      (if (i32.eqz (i32.and (local.get $i) (i32.const 3)))
        (then (drop (i32.atomic.rmw.and (local.get $word) (i32.xor (local.get $bit) (i32.const -1))))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 150000)))
    )
    (local.get $acc)
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 17. wide-arithmetic (4 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "wide-arithmetic",
        "case": "i64-add128-chain",
        "name": "i64.add128 / i64.sub128 Carry-Chain Throughput",
        "kind": "instruction-stress",
        "description": "Tight 128-bit addition and subtraction carry/borrow chain using i64.add128 and i64.sub128.",
        "validate_features": "wide-arithmetic",
        "spec_ops": ["i64.add128", "i64.sub128"],
        "wat": r"""(module
  (func (export "run") (result i32)
    (local $i i32) (local $alo i64) (local $ahi i64) (local $blo i64) (local $bhi i64)
    (local.set $alo (i64.const 0x9e3779b97f4a7c15))
    (local.set $ahi (i64.const 0x0123456789abcdef))
    (local.set $blo (i64.const 0xfedcba9876543211))
    (local.set $bhi (i64.const 0x517cc1b727220a95))
    (loop $L
      (i64.add128 (local.get $alo) (local.get $ahi) (local.get $blo) (local.get $bhi))
      (local.set $ahi) (local.set $alo)
      (i64.sub128 (local.get $blo) (local.get $bhi) (local.get $alo) (i64.const 1))
      (local.set $bhi) (local.set $blo)
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 300000)))
    )
    (i32.xor
      (i32.xor (i32.wrap_i64 (local.get $alo)) (i32.wrap_i64 (local.get $ahi)))
      (i32.xor (i32.wrap_i64 (local.get $blo)) (i32.wrap_i64 (local.get $bhi))))
  )
)""",
    },
    {
        "feature": "wide-arithmetic",
        "case": "i64-mul-wide-throughput",
        "name": "i64.mul_wide_u / i64.mul_wide_s Throughput",
        "kind": "instruction-stress",
        "description": "Data-dependent 64x64->128-bit widening multiplication chain exercising i64.mul_wide_u and i64.mul_wide_s.",
        "validate_features": "wide-arithmetic",
        "spec_ops": ["i64.mul_wide_u", "i64.mul_wide_s"],
        "wat": r"""(module
  (func (export "run") (result i32)
    (local $i i32) (local $x i64) (local $y i64) (local $lo i64) (local $hi i64) (local $acc i64)
    (local.set $x (i64.const 0x9e3779b97f4a7c15))
    (local.set $y (i64.const 0xbf58476d1ce4e5b9))
    (loop $L
      (i64.mul_wide_u (local.get $x) (local.get $y))
      (local.set $hi) (local.set $lo)
      (local.set $x (i64.xor (local.get $lo) (local.get $hi)))
      (i64.mul_wide_s (local.get $x) (i64.or (local.get $y) (i64.const 1)))
      (local.set $hi) (local.set $lo)
      (local.set $y (i64.add (local.get $lo) (local.get $hi)))
      (local.set $acc (i64.xor (local.get $acc) (local.get $y)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 200000)))
    )
    (i32.xor (i32.wrap_i64 (local.get $acc)) (i32.wrap_i64 (i64.shr_u (local.get $acc) (i64.const 32))))
  )
)""",
    },
    {
        "feature": "wide-arithmetic",
        "case": "u256-limb-multiply",
        "name": "256-bit Multi-Limb BigInt Multiplication",
        "kind": "real-world-kernel",
        "description": "4-limb x 4-limb (256-bit) schoolbook big-integer multiplication kernel built from i64.mul_wide_u and i64.add128.",
        "validate_features": "wide-arithmetic",
        "spec_ops": ["i64.mul_wide_u", "i64.add128"],
        "wat": r"""(module
  ;; 128x128 -> 256-bit multiply helper returning folded 128-bit state
  (func $mul128_step (param $a0 i64) (param $a1 i64) (param $b0 i64) (param $b1 i64) (result i64 i64)
    (local $p0lo i64) (local $p0hi i64)
    (local $p1lo i64) (local $p1hi i64)
    (local $p2lo i64) (local $p2hi i64)
    (local $p3lo i64) (local $p3hi i64)
    (local $r0 i64) (local $r1 i64) (local $r2 i64) (local $r3 i64)
    (i64.mul_wide_u (local.get $a0) (local.get $b0)) (local.set $p0hi) (local.set $p0lo)
    (i64.mul_wide_u (local.get $a0) (local.get $b1)) (local.set $p1hi) (local.set $p1lo)
    (i64.mul_wide_u (local.get $a1) (local.get $b0)) (local.set $p2hi) (local.set $p2lo)
    (i64.mul_wide_u (local.get $a1) (local.get $b1)) (local.set $p3hi) (local.set $p3lo)
    ;; Combine middle limbs with 128-bit carry
    (i64.add128 (local.get $p0hi) (local.get $p3lo) (local.get $p1lo) (local.get $p1hi))
    (local.set $r2) (local.set $r1)
    (i64.add128 (local.get $r1) (local.get $r2) (local.get $p2lo) (local.get $p2hi))
    (local.set $r2) (local.set $r1)
    (local.set $r0 (local.get $p0lo))
    (local.set $r3 (local.get $p3hi))
    ;; Fold 256-bit product into 128-bit next state
    (i64.xor (local.get $r0) (local.get $r2))
    (i64.xor (local.get $r1) (local.get $r3))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $a0 i64) (local $a1 i64) (local $b0 i64) (local $b1 i64)
    (local.set $a0 (i64.const 0x243f6a8885a308d3))
    (local.set $a1 (i64.const 0x13198a2e03707344))
    (local.set $b0 (i64.const 0xa4093822299f31d0))
    (local.set $b1 (i64.const 0x082efa98ec4e6c89))
    (loop $L
      (call $mul128_step (local.get $a0) (local.get $a1) (local.get $b0) (local.get $b1))
      (local.set $a1) (local.set $a0)
      (local.set $b0 (i64.add (local.get $b0) (i64.const 1)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 120000)))
    )
    (i32.xor (i32.wrap_i64 (local.get $a0)) (i32.wrap_i64 (local.get $a1)))
  )
)""",
    },
    {
        "feature": "wide-arithmetic",
        "case": "poly1305-mac-128",
        "name": "Poly1305-Style 128-bit MAC Accumulator",
        "kind": "real-world-kernel",
        "description": "Poly1305-style 128-bit modular multiply-accumulate over 32 KiB of message blocks using i64.mul_wide_u, i64.add128, and i64.sub128.",
        "validate_features": "wide-arithmetic",
        "spec_ops": ["i64.mul_wide_u", "i64.add128", "i64.sub128"],
        "wat": r"""(module
  (memory 1)
  (func (export "run") (result i32)
    (local $i i32) (local $pass i32) (local $x i64)
    (local $h0 i64) (local $h1 i64) (local $r0 i64) (local $r1 i64)
    (local $t0 i64) (local $t1 i64) (local $u0 i64) (local $u1 i64)
    (local.set $x (i64.const 0x123456789abcdef0))
    (loop $init
      (local.set $x (i64.add (i64.mul (local.get $x) (i64.const 6364136223846793005)) (i64.const 1)))
      (i64.store (local.get $i) (local.get $x))
      (local.set $i (i32.add (local.get $i) (i32.const 8)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 32768)))
    )
    (local.set $r0 (i64.const 0x0ffffffc0fffffff))
    (local.set $r1 (i64.const 0x0ffffffc0ffffffc))
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        ;; h += block
        (i64.add128 (local.get $h0) (local.get $h1) (i64.load (local.get $i)) (i64.load (i32.add (local.get $i) (i32.const 8))))
        (local.set $h1) (local.set $h0)
        ;; h = (h0 * r0) + ((h1 * r1) << 1) folded
        (i64.mul_wide_u (local.get $h0) (local.get $r0)) (local.set $t1) (local.set $t0)
        (i64.mul_wide_u (local.get $h1) (local.get $r1)) (local.set $u1) (local.set $u0)
        (i64.add128 (local.get $t0) (local.get $t1) (local.get $u0) (local.get $u1))
        (local.set $h1) (local.set $h0)
        (local.set $i (i32.add (local.get $i) (i32.const 16)))
        (br_if $inner (i32.lt_u (local.get $i) (i32.const 32768)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 40)))
    )
    (i32.xor (i32.wrap_i64 (local.get $h0)) (i32.wrap_i64 (local.get $h1)))
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 18. custom-page-sizes (3 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "custom-page-sizes",
        "case": "page-size-1-micro-alloc",
        "name": "Custom Page-Size-1 Dynamic Grow & Access",
        "kind": "instruction-stress",
        "description": "Byte-granular (pagesize 1) linear memory grown in small increments and accessed with bounds-checked loads/stores.",
        "validate_features": "custom-page-sizes",
        "spec_ops": ["memory (pagesize 1)", "memory.grow", "memory.size"],
        "wat": r"""(module
  (memory 1024 65536 (pagesize 1))
  (func (export "run") (result i32)
    (local $i i32) (local $pass i32) (local $sz i32) (local $acc i32)
    ;; Grow up to 16384 bytes (idempotent on subsequent runs)
    (loop $grow
      (if (i32.lt_u (memory.size) (i32.const 16384))
        (then
          (drop (memory.grow (i32.const 256)))
          (br $grow)))
    )
    (local.set $sz (memory.size))
    (loop $init
      (i32.store (local.get $i) (i32.mul (local.get $i) (i32.const 2654435761)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (local.get $sz)))
    )
    (loop $outer
      (local.set $i (i32.const 0))
      (loop $inner
        (local.set $acc (i32.xor (i32.rotl (local.get $acc) (i32.const 1)) (i32.load (local.get $i))))
        (local.set $i (i32.add (local.get $i) (i32.const 4)))
        (br_if $inner (i32.lt_u (local.get $i) (local.get $sz)))
      )
      (local.set $pass (i32.add (local.get $pass) (i32.const 1)))
      (br_if $outer (i32.lt_u (local.get $pass) (i32.const 48)))
    )
    (i32.xor (local.get $acc) (local.get $sz))
  )
)""",
    },
    {
        "feature": "custom-page-sizes",
        "case": "page-size-1-compact-arena",
        "name": "Compact 1-Byte-Page Embedded Ring Buffer",
        "kind": "real-world-kernel",
        "description": "Tightly-sized 4096-byte (pagesize 1) embedded ring buffer with dynamic bounds checking on random accesses.",
        "validate_features": "custom-page-sizes",
        "spec_ops": ["memory 4096 4096 (pagesize 1)", "i32.load", "i32.store"],
        "wat": r"""(module
  (memory 4096 4096 (pagesize 1))
  (func (export "run") (result i32)
    (local $i i32) (local $x i32) (local $idx i32) (local $acc i32)
    (loop $init
      (i32.store (local.get $i) (i32.add (local.get $i) (i32.const 13)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 4096)))
    )
    (local.set $i (i32.const 0))
    (local.set $x (i32.const 0x12345678))
    (loop $L
      (local.set $x (i32.add (i32.mul (local.get $x) (i32.const 1664525)) (i32.const 1013904223)))
      (local.set $idx (i32.and (i32.shr_u (local.get $x) (i32.const 16)) (i32.const 4092)))
      (local.set $acc (i32.xor (local.get $acc) (i32.load (local.get $idx))))
      (i32.store (local.get $idx) (i32.add (local.get $acc) (local.get $i)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 200000)))
    )
    (local.get $acc)
  )
)""",
    },
    {
        "feature": "custom-page-sizes",
        "case": "page-size-1-vs-64k-copy",
        "name": "Cross-Memory Copy (pagesize 1 <-> 64 KiB)",
        "kind": "real-world-kernel",
        "description": "Copies 4 KiB packets between a (pagesize 1) compact memory and a standard 64 KiB memory via multi-memory memory.copy.",
        "validate_features": "custom-page-sizes,multi-memory,bulk-memory",
        "spec_ops": ["memory (pagesize 1)", "memory.copy $m1 $m0"],
        "wat": r"""(module
  (memory $tiny 4096 4096 (pagesize 1))
  (memory $std 1)
  (func (export "run") (result i32)
    (local $i i32) (local $chk i32)
    (loop $init
      (i32.store $tiny (local.get $i) (i32.mul (local.get $i) (i32.const 1664525)))
      (local.set $i (i32.add (local.get $i) (i32.const 4)))
      (br_if $init (i32.lt_u (local.get $i) (i32.const 4096)))
    )
    (local.set $i (i32.const 0))
    (loop $L
      (memory.copy $std $tiny (i32.const 0) (i32.const 0) (i32.const 4096))
      (i32.store $std (i32.const 0) (i32.add (i32.load $std (i32.const 0)) (local.get $i)))
      (memory.copy $tiny $std (i32.const 0) (i32.const 0) (i32.const 4096))
      (local.set $chk (i32.xor (local.get $chk) (i32.load $tiny (i32.and (i32.mul (local.get $i) (i32.const 101)) (i32.const 4092)))))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 2000)))
    )
    (local.get $chk)
  )
)""",
    },

    # ══════════════════════════════════════════════════════════════════════
    # 19. stack-switching (4 workloads)
    # ══════════════════════════════════════════════════════════════════════
    {
        "feature": "stack-switching",
        "case": "suspend-resume-pingpong",
        "name": "Coroutine suspend / resume Ping-Pong",
        "kind": "instruction-stress",
        "description": "Tight 25,000-step suspend/resume loop measuring single-coroutine stack-switching context-switch latency.",
        "validate_features": "stack-switching,function-references,exceptions",
        "spec_ops": ["cont.new", "resume", "suspend"],
        "wat": r"""(module
  (type $fn (func (param i32) (result i32)))
  (type $ct (cont $fn))
  (tag $yield (param i32) (result i32))
  (elem declare func $worker)

  (func $worker (type $fn) (param $n i32) (result i32)
    (local $acc i32)
    (local.set $acc (i32.const 1))
    (loop $L
      (local.set $acc (suspend $yield (i32.add (local.get $acc) (local.get $n))))
      (local.set $n (i32.sub (local.get $n) (i32.const 1)))
      (br_if $L (i32.gt_s (local.get $n) (i32.const 0)))
    )
    (local.get $acc)
  )

  (func (export "run") (result i32)
    (local $k (ref $ct)) (local $v i32)
    (local.set $k (cont.new $ct (ref.func $worker)))
    (local.set $v (i32.const 25000))
    (loop $L
      (block $on_yield (result i32 (ref $ct))
        (return (resume $ct (on $yield $on_yield) (local.get $v) (local.get $k)))
      )
      (local.set $k)
      (local.set $v)
      (local.set $v (i32.xor (local.get $v) (i32.const 0x5a5a)))
      (br $L)
    )
    (i32.const 0)
  )
)""",
    },
    {
        "feature": "stack-switching",
        "case": "generator-fibonacci-stream",
        "name": "Lazy Coroutine Stream Generator",
        "kind": "real-world-kernel",
        "description": "Producer coroutine lazily yielding 20,000 Fibonacci/LCG stream values via suspend while consumer folds them.",
        "validate_features": "stack-switching,function-references,exceptions",
        "spec_ops": ["cont.new", "resume", "suspend"],
        "wat": r"""(module
  (type $gen_fn (func (result i32)))
  (type $gen_ct (cont $gen_fn))
  (tag $emit (param i32))
  (elem declare func $gen)

  (func $gen (type $gen_fn) (result i32)
    (local $i i32) (local $a i32) (local $b i32) (local $t i32)
    (local.set $a (i32.const 1))
    (local.set $b (i32.const 1))
    (loop $L
      (suspend $emit (local.get $a))
      (local.set $t (i32.add (local.get $a) (local.get $b)))
      (local.set $a (local.get $b))
      (local.set $b (local.get $t))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 20000)))
    )
    (local.get $a)
  )

  (func (export "run") (result i32)
    (local $k (ref $gen_ct)) (local $v i32) (local $acc i32)
    (local.set $k (cont.new $gen_ct (ref.func $gen)))
    (loop $L
      (block $on_emit (result i32 (ref $gen_ct))
        (return (i32.xor (local.get $acc) (resume $gen_ct (on $emit $on_emit) (local.get $k))))
      )
      (local.set $k)
      (local.set $v)
      (local.set $acc (i32.xor (i32.rotl (local.get $acc) (i32.const 3)) (local.get $v)))
      (br $L)
    )
    (i32.const 0)
  )
)""",
    },
    {
        "feature": "stack-switching",
        "case": "cooperative-scheduler-ring",
        "name": "4-Fiber Cooperative Round-Robin Scheduler",
        "kind": "real-world-kernel",
        "description": "Round-robin cooperative scheduler multiplexing 2 independent continuations via cont.new, cont.bind, resume, and suspend.",
        "validate_features": "stack-switching,function-references,exceptions",
        "spec_ops": ["cont.new", "cont.bind", "resume", "suspend"],
        "wat": r"""(module
  (type $task_fn (func (param i32) (result i32)))
  (type $task_ct (cont $task_fn))
  (type $step_fn (func (result i32)))
  (type $step_ct (cont $step_fn))
  (tag $yield (param i32))
  (elem declare func $fiber)

  (func $fiber (type $task_fn) (param $id i32) (result i32)
    (local $i i32) (local $v i32)
    (local.set $v (i32.add (local.get $id) (i32.const 17)))
    (loop $L
      (local.set $v (i32.xor (i32.mul (local.get $v) (i32.const 1664525)) (local.get $i)))
      (suspend $yield (local.get $v))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 8000)))
    )
    (local.get $v)
  )

  (func (export "run") (result i32)
    (local $k0 (ref $step_ct)) (local $k1 (ref $step_ct))
    (local $i i32) (local $acc i32) (local $v i32)
    (local.set $k0 (cont.bind $task_ct $step_ct (i32.const 1) (cont.new $task_ct (ref.func $fiber))))
    (local.set $k1 (cont.bind $task_ct $step_ct (i32.const 2) (cont.new $task_ct (ref.func $fiber))))
    ;; Interleave 8000 yields across both fibers
    (loop $sched
      (block $y0 (result i32 (ref $step_ct))
        (drop (resume $step_ct (on $yield $y0) (local.get $k0)))
        (unreachable)
      )
      (local.set $k0)
      (local.set $v)
      (local.set $acc (i32.add (local.get $acc) (local.get $v)))
      (block $y1 (result i32 (ref $step_ct))
        (drop (resume $step_ct (on $yield $y1) (local.get $k1)))
        (unreachable)
      )
      (local.set $k1)
      (local.set $v)
      (local.set $acc (i32.xor (local.get $acc) (local.get $v)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $sched (i32.lt_u (local.get $i) (i32.const 8000)))
    )
    ;; Final resume to complete both fibers
    (local.set $acc (i32.xor (local.get $acc) (resume $step_ct (local.get $k0))))
    (i32.xor (local.get $acc) (resume $step_ct (local.get $k1)))
  )
)""",
    },
    {
        "feature": "stack-switching",
        "case": "cont-bind-pipeline",
        "name": "Continuation Spawn & cont.bind Churn",
        "kind": "instruction-stress",
        "description": "Repeatedly allocates continuations with cont.new, binds arguments via cont.bind, and resumes to completion.",
        "validate_features": "stack-switching,function-references,exceptions",
        "spec_ops": ["cont.new", "cont.bind", "resume", "suspend"],
        "wat": r"""(module
  (type $fn2 (func (param i32 i32) (result i32)))
  (type $fn1 (func (param i32) (result i32)))
  (type $ct2 (cont $fn2))
  (type $ct1 (cont $fn1))
  (tag $ask (param i32) (result i32))
  (elem declare func $worker)

  (func $worker (type $fn2) (param $a i32) (param $b i32) (result i32)
    (i32.xor (i32.add (local.get $a) (local.get $b)) (suspend $ask (i32.mul (local.get $a) (i32.const 3))))
  )

  (func (export "run") (result i32)
    (local $i i32) (local $acc i32) (local $c (ref $ct1)) (local $k (ref $ct1)) (local $q i32)
    (loop $L
      (local.set $c (cont.bind $ct2 $ct1 (local.get $i) (cont.new $ct2 (ref.func $worker))))
      (block $done
        (block $on_ask (result i32 (ref $ct1))
          (local.set $acc (i32.xor (local.get $acc) (resume $ct1 (on $ask $on_ask) (local.get $acc) (local.get $c))))
          (br $done)
        )
        (local.set $k)
        (local.set $q)
        (local.set $acc (i32.xor (local.get $acc) (resume $ct1 (i32.add (local.get $q) (i32.const 11)) (local.get $k))))
      )
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $L (i32.lt_u (local.get $i) (i32.const 3000)))
    )
    (local.get $acc)
  )
)""",
    },
]
