export function run() {
  const solar = 4 * Math.PI * Math.PI;
  const dpy = 365.24;
  const x = [0, 4.841431442464721, 8.34336671824458, 12.894369562139131, 15.379697114850917];
  const y = [0, -1.1603200440274284, 4.124798564124305, -15.111151401698631, -25.919314609987964];
  const z = [0, -0.10362204447112311, -0.4035234171143214, -0.22330757889265573, 0.17925877295037118];
  const vx = [
    0,
    1.660076642744037e-3 * dpy,
    -2.767425107268624e-3 * dpy,
    2.964601375647616e-3 * dpy,
    2.6806777249038932e-3 * dpy,
  ];
  const vy = [
    0,
    7.699011184197404e-3 * dpy,
    4.998528012349172e-3 * dpy,
    2.3784717395948095e-3 * dpy,
    1.628241700382423e-3 * dpy,
  ];
  const vz = [
    0,
    -6.90460016972063e-5 * dpy,
    2.3041729757376393e-5 * dpy,
    -2.9658956854023756e-5 * dpy,
    -9.515922545197159e-5 * dpy,
  ];
  const m = [
    solar,
    9.547919384243266e-4 * solar,
    2.858859806661308e-4 * solar,
    4.366244043351563e-5 * solar,
    5.1513890204661145e-5 * solar,
  ];
  let px = 0;
  let py = 0;
  let pz = 0;
  for (let i = 0; i < 5; i++) {
    px += vx[i] * m[i];
    py += vy[i] * m[i];
    pz += vz[i] * m[i];
  }
  vx[0] = -px / solar;
  vy[0] = -py / solar;
  vz[0] = -pz / solar;
  const dt = 0.01;
  for (let step = 0; step < 25000; step++) {
    for (let i = 0; i < 5; i++) {
      for (let j = i + 1; j < 5; j++) {
        const dx = x[i] - x[j];
        const dy = y[i] - y[j];
        const dz = z[i] - z[j];
        const d2 = dx * dx + dy * dy + dz * dz;
        const mag = dt / (d2 * Math.sqrt(d2));
        const mi = m[j] * mag;
        const mj = m[i] * mag;
        vx[i] = vx[i] - dx * mi;
        vy[i] = vy[i] - dy * mi;
        vz[i] = vz[i] - dz * mi;
        vx[j] = vx[j] + dx * mj;
        vy[j] = vy[j] + dy * mj;
        vz[j] = vz[j] + dz * mj;
      }
    }
    for (let i = 0; i < 5; i++) {
      x[i] = x[i] + dt * vx[i];
      y[i] = y[i] + dt * vy[i];
      z[i] = z[i] + dt * vz[i];
    }
  }
  let e = 0;
  for (let i = 0; i < 5; i++) {
    e += 0.5 * m[i] * (vx[i] * vx[i] + vy[i] * vy[i] + vz[i] * vz[i]);
    for (let j = i + 1; j < 5; j++) {
      const dx = x[i] - x[j];
      const dy = y[i] - y[j];
      const dz = z[i] - z[j];
      e -= (m[i] * m[j]) / Math.sqrt(dx * dx + dy * dy + dz * dz);
    }
  }
  return Math.trunc(e * -1000000000) & 0x7fffffff;
}
