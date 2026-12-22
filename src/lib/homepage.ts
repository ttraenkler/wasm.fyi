import type { MachineId } from './data/types';
import type { FeatureEntrant, FeatureSummary } from './feature-summary';
export type HomeMetric = 'steady' | 'compile' | 'inst' | 'calls' | 'rss' | 'e2e';
export const HOME_METRICS: Record<HomeMetric, {label: string; group: 'lat' | 'mem'}> = {
 compile:{label:'Eager compile',group:'lat'},inst:{label:'Instantiate',group:'lat'},e2e:{label:'Cold start',group:'lat'},steady:{label:'Execution',group:'lat'},calls:{label:'Call latency',group:'lat'},rss:{label:'Memory',group:'mem'}
};
export interface HomeMachine {
 host:string;updated:string|null;workloads:number;features:FeatureSummary|null;
 metrics:Record<HomeMetric,{total:number;rows:{c:FeatureEntrant;v:number;bar:number}[]}>;
}
export interface Homepage {schema:1;revision:string;samples:{all:number;latest:number};machines:Partial<Record<MachineId,HomeMachine>>}
