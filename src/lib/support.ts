import { viewData } from './view-data';
import { FEATURE_CFG, configVersion } from './data/runtimes';
import { compatCell, featureContracts, type Scope } from './model';
import { declaredFeature, type AdapterFeatureManifest } from './data/adapters';
// Feature-support cell helpers shared by the Features matrix and proposal pages.
import { SUPC } from './data/features';
import type { CfgId, FeatureRow, SupportCode } from './data/types';

export interface DeclaredCellView {
	glyph: string;
	short: string;
	label: string;
	color: string;
	bg: string;
	detail: string;
}

/** Visual presentation for self-declared statuses in engines/<id>/features.json. */
export function declaredSupportCell(decl: AdapterFeatureManifest): DeclaredCellView {
	const st = decl.status;
	const extra = [
		decl.flag ? `Flag: ${decl.flag}` : '',
		decl.plugin ? `Plugin: ${decl.plugin}` : '',
		decl.since ? `Since: ${decl.since}` : '',
		decl.tracking ? `Tracking: ${decl.tracking}` : '',
		decl.note || ''
	]
		.filter(Boolean)
		.join('\n');
	switch (st) {
		case 'default':
			return { glyph: '●', short: 'supported', label: 'Supported (declared)', color: 'var(--fg)', bg: 'oklch(0.72 0.14 150 / 0.14)', detail: extra || 'Declared supported by default in engines/<id>/features.json.' };
		case 'flag':
			return { glyph: '⚑', short: 'flag', label: 'Behind a flag', color: 'oklch(0.80 0.14 75)', bg: 'oklch(0.77 0.14 75 / 0.14)', detail: extra || 'Declared available behind an explicit CLI or API flag.' };
		case 'plugin':
			return { glyph: '⚯', short: 'plugin', label: 'Via plugin', color: 'oklch(0.76 0.13 230)', bg: 'oklch(0.72 0.13 230 / 0.14)', detail: extra || 'Declared available through an external plugin or extension.' };
		case 'partial':
			return { glyph: '◐', short: 'partial', label: 'Partial support', color: 'oklch(0.80 0.14 60)', bg: 'oklch(0.77 0.14 60 / 0.14)', detail: extra || 'Declared partially implemented.' };
		case 'in-progress':
			return { glyph: '◌', short: 'in progress', label: 'In progress', color: 'oklch(0.76 0.12 290)', bg: 'oklch(0.72 0.12 290 / 0.14)', detail: extra || 'Actively under development.' };
		case 'not-planned':
			return { glyph: '·', short: 'not planned', label: 'Not planned', color: 'var(--fg3)', bg: 'transparent', detail: extra || 'Explicitly out of scope or not planned for this engine.' };
		case 'na':
			return { glyph: '·', short: 'n/a', label: 'Not applicable', color: 'var(--fg3)', bg: 'transparent', detail: extra || 'Not applicable to this runtime (e.g. JS-only proposal on a non-JS host).' };
		case 'unsupported':
		default:
			return { glyph: '—', short: 'unsupported', label: 'Unsupported', color: 'var(--fg3)', bg: 'transparent', detail: extra || 'Declared unsupported.' };
	}
}

export const supportCell = (code: SupportCode) => ({
	glyph: SUPC[code][0],
	text: SUPC[code][1],
	color: code === 'y' || code === 'f' || code === 'p' ? 'var(--fg)' : 'var(--fg3)',
	bg:
		code === 'y'
			? 'oklch(0.72 0.14 150 / 0.18)'
			: code === 'f' || code === 'p'
				? 'oklch(0.77 0.14 60 / 0.16)'
				: 'transparent'
});

/** Browser cells hold the first version enabled by default, or a support code. */
export const browserCell = (v: string) =>
	/^\d/.test(v) ? { ...supportCell('y'), text: v } : supportCell(v as SupportCode);

/** Support follows recorded configurations, falling back to engines/<id>/features.json declarations. */
export const supportOf = (rid:string,f:FeatureRow,scope:Scope):SupportCode => {
  if(rid==='wago' && pluginSupportEvidence(f.id,scope.machine))return 'y';
  const counts=FEATURE_CFG.filter(c=>c.rt===rid).map(c=>({config:c,result:compatCell(f.id,c.id,scope)})).filter(x=>x.result.run);
  if(counts.length){
    const complete=counts.filter(({result:c})=>c.total>0 && c.pass===c.total);
    if(complete.some(x=>x.config.id!=='S'))return 'y';
    if(complete.length)return 'f';
    if(counts.some(x=>x.result.pass>0))return 'p';
  }
  const decl=declaredFeature(rid,f.id);
  if(decl){
    if(decl.status==='default')return 'y';
    if(decl.status==='flag' || decl.status==='plugin')return 'f';
    if(decl.status==='partial' || decl.status==='in-progress')return 'p';
    if(decl.status==='unsupported')return 'n';
    if(decl.status==='not-planned' || decl.status==='na')return '-';
  }
  return '?';
};

/** Documented plugin availability derived dynamically from engines/<id>/features.json. */
export function declaredPlugin(rid: string, featureId: string): { plugin: string; source: string } | undefined {
  const decl = declaredFeature(rid, featureId);
  if (!decl || decl.status !== 'plugin') return undefined;
  const name = decl.plugin || `${rid} plugin`;
  const source = name.includes('/') && !name.startsWith('http') ? `https://github.com/${name}` : name;
  return { plugin: name, source };
}

export function runtimeSupportCell(rid:string,f:FeatureRow,scope:Scope) {
  const code=supportOf(rid,f,scope);
  const plugin=declaredPlugin(rid,f.id);
  const configurations=FEATURE_CFG.filter(c=>c.rt===rid).map(c=>({c,result:compatCell(f.id,c.id,scope)})).filter(x=>x.result.run);
  const best=[...configurations].sort((a,b)=>b.result.pass-a.result.pass || a.result.fail-b.result.fail)[0];
  const suite=plugin?pluginSupportEvidence(f.id,scope.machine,rid):undefined;
  const detail=[
    ...(suite?[`${suite.label}: ${suite.passed}/${suite.total} passed, ${suite.failed} failed, ${suite.skipped} skipped (${suite.version}). ${plugin!.source}`]:[]),
    ...configurations.map(({c,result:r})=>`${c.be} · ${configVersion(scope.machine,c.id)}: ${r.pass}/${r.total} passed, ${r.fail+r.crash} failed, ${r.skip} skipped`)
  ].join('\n');
  if(plugin && !best && suite)return {...supportCell('y'),text:'supported via plugin',detail:`Published correctness suite supports this plugin. No benchmark contracts were collected for this feature. ${detail}`};
  if(plugin && !best)return {...supportCell('f'),text:`via plugin (${plugin.plugin})`,detail:`Available through ${plugin.plugin}. ${plugin.source}`};
  const decl=declaredFeature(rid,f.id);
  if(!best && decl){
    const d=declaredSupportCell(decl);
    return {glyph:d.glyph,text:d.label,color:d.color,bg:d.bg,detail:d.detail};
  }
  if(!best)return {...supportCell('?'),text:'not collected',detail:'No feature test run collected for this engine on the selected host.'};
  if(plugin){
    const measuredCode:SupportCode=best.result.total>0&&best.result.pass===best.result.total?'y':best.result.pass>0?'p':'?';
    const failed=best.result.fail+best.result.crash>0;
    return {...supportCell(measuredCode),glyph:measuredCode==='?'&&failed?'✕':supportCell(measuredCode).glyph,
      color:measuredCode==='?'&&failed?'var(--st-fail)':supportCell(measuredCode).color,
      text:best.result.pass===best.result.total?'corpus passed':best.result.pass?'partial corpus':failed?'rejected / failed':'adapter unsupported',detail};
  }
  if(code==='?' && best.result.fail+best.result.crash)return {...supportCell('?'),glyph:'✕',text:'rejected / failed',color:'var(--st-fail)',detail};
  return {...supportCell(code),text:code==='y'?'corpus passed':code==='f'?'corpus passed · flag':code==='p'?'partial corpus':'adapter unsupported',detail};
}

/** Versions with feature results for a runtime, or for one configuration (backend) of it when `cid` is given. */
export function engineFeatureVersions(rid:string,scope:Scope,channel:'stable'|'development',cid?:CfgId) {
  const ids=FEATURE_CFG.filter(c=>c.rt===rid && (!cid || c.id===cid) && viewData.configurations[c.id]!=='v8-wasmfx').map(c=>c.id);
  return [...new Set(viewData.featureVersions[scope.machine].filter(v=>ids.some(id=>viewData.configurations[id]===v.id) && v.channel===channel).map(v=>v.version))];
}
/** Feature support for a runtime across its backends, or for a single configuration when `cid` is given. */
export function runtimeFeatureTrack(rid:string,f:FeatureRow,scope:Scope,channel:'stable'|'development',version?:string,cid?:CfgId) {
  if(rid==='v8' && f.id==='wasi-p1')return {...supportCell('?'),text:'Node host API · unmeasured',detail:'Node.js provides a WASI Preview 1 host for V8 modules, and the benchmark adapter now exposes wasi-command. A sealed V8/Node WASI corpus run has not been collected yet.',version:'',channel,expected:featureContracts(f.id).length,pass:0,configurations:[]};
  const selected=version || engineFeatureVersions(rid,scope,channel,cid)[0];
  const ids=FEATURE_CFG.filter(c=>c.rt===rid && (!cid || c.id===cid)).map(c=>viewData.configurations[c.id]);
  // One pinned identity supplies a complete family; older identities and other
  // compiler modes cannot fill its missing contracts.
  const candidates=viewData.featureVersions[scope.machine].filter(v=>ids.includes(v.id) && v.channel===channel && v.version===selected);
  const latest=new Map<string,(typeof candidates)[number]>();
  for(const v of candidates)if(!latest.has(v.id))latest.set(v.id,v);
  const counts=[...latest.values()].flatMap(v=>{const x=v.features.find(x=>x.id===f.id);return x && x.total>0?[{v,f:x}]:[];});
  const expected=featureContracts(f.id).length;
  const complete=counts.filter(x=>x.f.total===expected && x.f.pass===expected);
  const code:SupportCode=complete.length?'y':counts.some(x=>x.f.pass>0)?'p':'?';
  const failed=counts.some(x=>x.f.failed>0);
  const detail=counts.map(({v,f})=>`${v.description.backend} · ${v.version}: ${f.pass}/${expected} passed, ${f.failed} failed, ${f.unsupported} unsupported\n${f.reasons.join('\n')}`).join('\n');
  const best=complete[0] || [...counts].sort((a,b)=>b.f.pass-a.f.pass || a.f.failed-b.f.failed)[0];
  return {...supportCell(code),glyph:code==='?'&&failed?'✕':supportCell(code).glyph,
    color:code==='?'&&failed?'var(--st-fail)':supportCell(code).color,
    text:!counts.length?'not collected':code==='y'?'corpus passed':code==='p'?'partial corpus':failed?'rejected / failed':'adapter unsupported',detail,
    version:selected || '',channel,expected,pass:best?.f.pass || 0,
    configurations:counts.map(({v,f})=>({id:v.id,backend:v.description.backend,version:v.version,collectedAt:v.collectedAt,source:v.source,pass:f.pass,total:expected,failed:f.failed,skipped:f.total-f.pass-f.failed,missing:expected-f.total,contracts:f.contracts}))};
}

export type FeatureTrack = ReturnType<typeof runtimeFeatureTrack>;

/** Official/plugin suite evidence remains separate from performance contracts. */
export interface PluginTestEvidence {scope?:string;label:string;official:boolean;passed:number;failed:number;skipped:number;total:number;created:string;version:string;engine:string;evidence:string}
export const pluginTests:Record<'m1'|'m2'|'m3',Partial<Record<string,PluginTestEvidence>>>={m1:{},m2:{},m3:{}};

export function pluginSupportEvidence(feature:string,machine:'m1'|'m2'|'m3',rid='wago') {
  if(!declaredPlugin(rid,feature))return undefined;
  return pluginTests[machine][feature];
}
