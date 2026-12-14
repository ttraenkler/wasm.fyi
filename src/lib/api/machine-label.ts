import type { MachineId } from '../data/types';

export interface MachineDeclaration {
	id: string;
	slug: string;
	tier?: 'official' | 'author' | 'community' | string;
	name: string;
	label: string;
	owner?: { github: string; name?: string };
	type?: string;
	status?: 'active' | 'offline' | 'retired' | string;
	default?: boolean;
	os: string;
	arch: string;
	kernel?: string;
	hardware: {
		model?: string;
		cpu: string;
		microarchitecture?: string;
		cores_total: number;
		cores_performance?: number;
		cores_efficiency?: number;
		threads?: number;
		smt?: string;
		memory_bytes?: number;
		memory_type?: string;
	};
	benchmark_policy?: {
		pinned_cpu?: string;
		governor?: string;
		turbo?: string;
		perf_available?: boolean;
		power_requirement?: string;
	};
	notes?: string[];
}

const rawModules = import.meta.glob<MachineDeclaration>('../../../machines/*/*.json', {
	eager: true,
	import: 'default'
});

const TIER_RANK: Record<string, number> = { official: 0, author: 1, community: 2 };

export const DECLARED_MACHINES: MachineDeclaration[] = Object.entries(rawModules)
	.map(([path, decl]) => {
		const parts = path.split('/');
		const folder = parts[parts.length - 2] || '';
		const tier = decl.tier || folder;
		const slug = decl.slug || `${tier}-${decl.id}`;
		return { ...decl, tier, slug };
	})
	.sort((a, b) => {
		if (Boolean(a.default) !== Boolean(b.default)) return a.default ? -1 : 1;
		const ti = TIER_RANK[a.tier || ''] ?? 3;
		const tj = TIER_RANK[b.tier || ''] ?? 3;
		if (ti !== tj) return ti - tj;
		if ((a.status === 'active') !== (b.status === 'active')) return a.status === 'active' ? -1 : 1;
		return a.id.localeCompare(b.id);
	});

const SLOTS: MachineId[] = ['m1', 'm2', 'm3'];

export const MACHINE_BY_SLOT: Partial<Record<MachineId, MachineDeclaration>> = Object.fromEntries(
	DECLARED_MACHINES.slice(0, SLOTS.length).map((m, i) => [SLOTS[i], m])
);

/** The benchmark machines by name, loaded from machines/<tier>/*.json. */
export const MACHINE_NAMES: Record<MachineId, string> = {
	m1: MACHINE_BY_SLOT.m1?.name ?? 'm1',
	m2: MACHINE_BY_SLOT.m2?.name ?? 'm2',
	m3: MACHINE_BY_SLOT.m3?.name ?? 'm3'
};

/** Canonical URL slugs (`?m=<tier>-<device>`), loaded from machines/<tier>/*.json. */
export const MACHINE_SLUGS: Record<MachineId, string> = {
	m1: MACHINE_BY_SLOT.m1?.slug ?? 'm1',
	m2: MACHINE_BY_SLOT.m2?.slug ?? 'm2',
	m3: MACHINE_BY_SLOT.m3?.slug ?? 'm3'
};

const MACHINE_ALIASES: Record<string, MachineId> = (() => {
	const map: Record<string, MachineId> = {};
	for (const slot of SLOTS) {
		map[slot] = slot;
		const decl = MACHINE_BY_SLOT[slot];
		if (!decl) continue;
		map[decl.slug.toLowerCase()] = slot;
		map[decl.id.toLowerCase()] = slot;
	}
	return map;
})();

export function parseMachineParam(raw: string | null | undefined): MachineId | undefined {
	if (!raw) return undefined;
	return MACHINE_ALIASES[raw.trim().toLowerCase()];
}

export function formatMachineParam(machine: MachineId): string {
	return MACHINE_SLUGS[machine] ?? machine;
}

export function machineSlotFor(platform: { machineId?: string; slug?: string; arch?: string; cpu?: string }): MachineId {
	if (platform.slug) {
		const hit = parseMachineParam(platform.slug);
		if (hit) return hit;
	}
	if (platform.machineId) {
		const hit = parseMachineParam(platform.machineId);
		if (hit) return hit;
	}
	// Fallback for legacy/test fixtures without explicit machineId/slug.
	for (const slot of SLOTS) {
		const decl = MACHINE_BY_SLOT[slot];
		if (!decl) continue;
		if (platform.cpu && decl.hardware.cpu.toLowerCase().includes(platform.cpu.toLowerCase())) return slot;
		if (platform.cpu && platform.cpu.toLowerCase().includes(decl.name.toLowerCase())) return slot;
	}
	if (platform.arch) {
		const match = SLOTS.find((slot) => MACHINE_BY_SLOT[slot]?.arch === platform.arch);
		if (match) return match;
	}
	return 'm1';
}
