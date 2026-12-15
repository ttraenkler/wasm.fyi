import { resolveEngineMeta } from './adapters';
import type { Cfg } from './types';

export function engineMarker(engine: string) {
	const meta = resolveEngineMeta(engine);
	return { runtime: meta.rt, color: meta.color, pattern: meta.pattern };
}

export function markerDash({ pattern, hollow }: Pick<Cfg, 'pattern' | 'hollow'>) {
	switch (pattern) {
		case 'diagonal': return '2 2';
		case 'split': return '6 2 2 2';
		default: return hollow ? '4 3' : 'none';
	}
}
