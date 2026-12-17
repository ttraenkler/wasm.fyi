import {describe,it,expect} from 'vitest';
import {preferredMachine} from './preferred-machine';
import {MACHINE_BY_SLOT} from './api/machine-label';

const armSlot = (['m1', 'm2', 'm3'] as const).find((s) => /^(arm|aarch64)/i.test(MACHINE_BY_SLOT[s]?.arch || '')) ?? 'm1';
const x86Slot = (['m1', 'm2', 'm3'] as const).find((s) => /^(x86|amd64|x64)/i.test(MACHINE_BY_SLOT[s]?.arch || '')) ?? 'm2';

describe('visitor machine default',()=>{
 it('uses the reported CPU architecture before platform hints',async()=>{
  expect(await preferredMachine({userAgent:'Macintosh',userAgentData:{getHighEntropyValues:async()=>({architecture:'x86'})}})).toBe(x86Slot);
  expect(await preferredMachine({userAgent:'Windows',userAgentData:{getHighEntropyValues:async()=>({architecture:'arm'})}})).toBe(armSlot);
 });
 it('defaults Apple/ARM platforms to ARM64 and x86 desktop platforms to AMD64',async()=>{
  expect(await preferredMachine({userAgent:'Mozilla Macintosh Intel Mac OS X',platform:'MacIntel'})).toBe(armSlot);
  expect(await preferredMachine({userAgent:'Linux x86_64'})).toBe(x86Slot);
  expect(await preferredMachine({userAgent:'Linux aarch64'})).toBe(armSlot);
 });
 it('recovers from withheld or stalled client hints',async()=>{
  expect(await preferredMachine({userAgent:'Macintosh',userAgentData:{getHighEntropyValues:async()=>{throw Error('denied')}}})).toBe(armSlot);
  expect(await preferredMachine({userAgent:'Windows',userAgentData:{getHighEntropyValues:()=>new Promise(()=>{})}},1)).toBe(x86Slot);
 });
});
