<script lang="ts">
	import type { CfgId } from '$lib/data/types';
	import { featureContracts } from '$lib/model';
	import { viewData } from '$lib/view-data';
	import { ui } from '$lib/state.svelte';
	import { ST } from '$lib/data/status';
	import { heatPassRate } from '$lib/heat';

	let { family, ids }: { family: string; ids: CfgId[]; mode?: 'support' } = $props();

	const cases = $derived.by(() => {
		const contracts = featureContracts(family);
		return [...new Set(contracts.map((w) => w.id.split('/')[2]))].map((name) => {
			const all = contracts.filter((w) => w.id.split('/')[2] === name);
			const purpose = all[0]?.purpose || '';
			const cells = ids.map((id) => {
				const versions = viewData.featureVersions[ui.scope.machine].filter(
					(v) => v.id === viewData.configurations[id] && v.features.some((f) => f.id === family && f.total > 0)
				);
				const version = versions.find((v) => v.channel === 'stable') || versions.find((v) => v.channel === 'development');
				const results = version?.features.find((f) => f.id === family)?.contracts.filter((c) => c.workload.split('/')[2] === name) || [];
				const passed = results.filter((c) => c.status === 'passed').length;
				const failed = results.filter((c) => c.status === 'failed').length;
				const measured = results.length > 0;
				const allPassed = measured && passed === results.length;
				const partial = measured && passed > 0 && passed < results.length;
				return {
					text: allPassed ? '✓' : partial ? '◐' : measured ? '✕' : ST.nm[0],
					bg: measured ? heatPassRate(passed, results.length) : 'transparent',
					color: allPassed ? 'var(--st-pass)' : partial ? 'var(--fg)' : failed ? 'var(--st-fail)' : measured ? 'var(--fg2)' : 'var(--fg3)',
					channel: version?.channel || ('stable' as const),
					tip: measured
						? `${passed}/${results.length} passed${failed ? ` · ${failed} failed` : ''}${results.length - passed - failed ? ` · ${results.length - passed - failed} unsupported` : ''}`
						: 'Not tested'
				};
			});
			return { name, label: name.replace(/-/g, ' '), purpose, contracts: all.length, cells };
		});
	});
</script>

{#each cases as item (item.name)}
	<tr class="corpus-row">
		<td class="stick corpus-name">
			<span>{item.label}</span>
			{#if item.purpose}<span class="micro fg3">{item.purpose}</span>{/if}
		</td>
		{#each item.cells as cell, k (ids[k])}
			<td class="p0 mcell" style:background={cell.bg}>
				<button
					class="cellbtn corpus-cell"
					data-tip={cell.tip}
					style:color={cell.color}
					onclick={() => (ui.drawer = { type: 'support', fam: family, c: ids[k], channel: cell.channel, peers: ids })}
				>
					<span class="sym nowrap">{cell.text}</span>
				</button>
			</td>
		{/each}
	</tr>
{/each}

<style>
	.corpus-name {
		padding: 5px 12px 5px 34px;
		background: var(--bg);
		font-size: 12px;
	}
	.corpus-name span {
		display: block;
	}
	.mcell {
		border-left: 1px solid var(--line);
	}
	.corpus-cell {
		display: flex;
		align-items: center;
		justify-content: center;
		min-height: 28px;
		padding: 3px 8px;
		color: var(--fg);
	}
	.sym {
		font-size: 13px;
		font-weight: 600;
		line-height: 1;
	}
</style>
