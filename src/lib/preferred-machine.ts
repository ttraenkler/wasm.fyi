import type {MachineId} from './data/types';
import {MACHINE_BY_SLOT} from './api/machine-label';

type Visitor = {
 userAgent:string;
 platform?:string;
 userAgentData?:{getHighEntropyValues?:(hints:string[])=>Promise<{architecture?:string}>};
};

function slotForArch(target:'arm64'|'amd64'):MachineId {
 for(const slot of ['m1','m2','m3'] as MachineId[]){
  const arch=MACHINE_BY_SLOT[slot]?.arch?.toLowerCase()||'';
  if(target==='arm64'&&/^(arm|aarch64)/.test(arch))return slot;
  if(target==='amd64'&&/^(x86|amd64|x64)/.test(arch))return slot;
 }
 return 'm1';
}

export async function preferredMachine(visitor:Visitor, timeoutMs=500):Promise<MachineId> {
 const armSlot=slotForArch('arm64');
 const x86Slot=slotForArch('amd64');
 let timer:ReturnType<typeof setTimeout>|undefined;
 try {
  const hints=visitor.userAgentData?.getHighEntropyValues?.(['architecture']);
  if(hints){
   const value=await Promise.race([hints,new Promise<null>(resolve=>{timer=setTimeout(()=>resolve(null),timeoutMs)})]);
   const arch=value?.architecture?.toLowerCase()||'';
   if(/^(arm|aarch64)/.test(arch))return armSlot;
   if(/^(x86|amd64|x64)/.test(arch))return x86Slot;
  }
 }catch {/* Browser privacy settings may withhold architecture. */}
 finally {if(timer)clearTimeout(timer)}
 // Safari hides Mac CPU architecture; use Apple Silicon (ARM64) as its platform default.
 return /arm|aarch64|iphone|ipad|android|macintosh|macintel/i.test(visitor.userAgent+' '+(visitor.platform||''))?armSlot:x86Slot;
}
