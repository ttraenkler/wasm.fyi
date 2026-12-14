const MAX_KEYS = 15;
const MAX_NODES = 1024;
const NODE_N = new Int32Array(MAX_NODES);
const NODE_LEAF = new Uint8Array(MAX_NODES);
const NODE_KEYS = new Int32Array(MAX_NODES * MAX_KEYS);
const NODE_VALS = new Int32Array(MAX_NODES * MAX_KEYS);
const NODE_CHILD = new Int32Array(MAX_NODES * (MAX_KEYS + 1));
let nodeCount: i32 = 0;
let root: i32 = 0;

function allocNode(leaf: u8): i32 {
  const id = nodeCount++;
  NODE_N[id] = 0;
  NODE_LEAF[id] = leaf;
  return id;
}

function splitChild(parent: i32, idx: i32): void {
  const full = NODE_CHILD[parent * 16 + idx];
  const right = allocNode(NODE_LEAF[full]);
  const mid = 7;
  NODE_N[right] = 7;
  for (let j = 0; j < 7; j++) {
    NODE_KEYS[right * 15 + j] = NODE_KEYS[full * 15 + mid + 1 + j];
    NODE_VALS[right * 15 + j] = NODE_VALS[full * 15 + mid + 1 + j];
  }
  if (NODE_LEAF[full] == 0) {
    for (let j = 0; j < 8; j++) NODE_CHILD[right * 16 + j] = NODE_CHILD[full * 16 + mid + 1 + j];
  }
  NODE_N[full] = mid;
  for (let j = NODE_N[parent]; j >= idx + 1; j--) NODE_CHILD[parent * 16 + j + 1] = NODE_CHILD[parent * 16 + j];
  NODE_CHILD[parent * 16 + idx + 1] = right;
  for (let j = NODE_N[parent] - 1; j >= idx; j--) {
    NODE_KEYS[parent * 15 + j + 1] = NODE_KEYS[parent * 15 + j];
    NODE_VALS[parent * 15 + j + 1] = NODE_VALS[parent * 15 + j];
  }
  NODE_KEYS[parent * 15 + idx] = NODE_KEYS[full * 15 + mid];
  NODE_VALS[parent * 15 + idx] = NODE_VALS[full * 15 + mid];
  NODE_N[parent]++;
}

function insertNonFull(x: i32, k: i32, v: i32): void {
  let i = NODE_N[x] - 1;
  if (NODE_LEAF[x] != 0) {
    while (i >= 0 && k < NODE_KEYS[x * 15 + i]) {
      NODE_KEYS[x * 15 + i + 1] = NODE_KEYS[x * 15 + i];
      NODE_VALS[x * 15 + i + 1] = NODE_VALS[x * 15 + i];
      i--;
    }
    NODE_KEYS[x * 15 + i + 1] = k;
    NODE_VALS[x * 15 + i + 1] = v;
    NODE_N[x]++;
  } else {
    while (i >= 0 && k < NODE_KEYS[x * 15 + i]) i--;
    i++;
    if (NODE_N[NODE_CHILD[x * 16 + i]] == MAX_KEYS) {
      splitChild(x, i);
      if (k > NODE_KEYS[x * 15 + i]) i++;
    }
    insertNonFull(NODE_CHILD[x * 16 + i], k, v);
  }
}

function insert(k: i32, v: i32): void {
  if (NODE_N[root] == MAX_KEYS) {
    const s = allocNode(0);
    NODE_CHILD[s * 16] = root;
    root = s;
    splitChild(s, 0);
  }
  insertNonFull(root, k, v);
}

function lookup(k: i32): i32 {
  let x = root;
  while (true) {
    let i = 0;
    const n = NODE_N[x];
    while (i < n && k > NODE_KEYS[x * 15 + i]) i++;
    if (i < n && k == NODE_KEYS[x * 15 + i]) return NODE_VALS[x * 15 + i];
    if (NODE_LEAF[x] != 0) return -1;
    x = NODE_CHILD[x * 16 + i];
  }
}

export function main(): i32 {
  let acc: u32 = 2166136261;
  for (let iter = 0; iter < 4; iter++) {
    nodeCount = 0;
    root = allocNode(1);
    let s: u32 = 0x12345678 + <u32>iter;
    for (let i = 0; i < 4096; i++) {
      s = s * 1664525 + 1013904223;
      insert(<i32>(s >>> 1), i * 7 + 3);
    }
    s = 0x12345678 + <u32>iter;
    for (let i = 0; i < 4096; i++) {
      s = s * 1664525 + 1013904223;
      acc = (acc ^ <u32>lookup(<i32>(s >>> 1))) * 16777619;
    }
  }
  return <i32>(acc & 0x7fffffff);
}
