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
				const status = failed ? ST.failed : results.length ? ST.unsupported : ST.nm;
				return {
					text: passed === results.length && results.length > 0 ? 'pass' : passed ? `${passed}/${results.length}` : status[0],
					bg: passed > 0 || failed > 0 ? heatPassRate(passed, results.length) : 'transparent',
					color: passed ? 'var(--fg)' : status[2],
					channel: version?.channel || ('stable' as const),
					tip: results.length
						? `${passed} passed · ${failed} failed · ${results.length - passed - failed} unsupported`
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
			<td class="p0" style:background={cell.bg}>
				<button
					class="cellbtn corpus-cell"
					data-tip={cell.tip}
					style:color={cell.color}
					onclick={() => (ui.drawer = { type: 'support', fam: family, c: ids[k], channel: cell.channel, peers: ids })}
				>
					<span class="mono s12 nowrap">{cell.text}</span>
				</button>
			</td>
		{/each}
	</tr>
{/each}

<style>
	.corpus-name {
		padding: 4px 12px 4px 34px;
		background: var(--bg);
		font-size: 12px;
	}
	.corpus-name span {
		display: block;
	}
	.corpus-cell {
		display: flex;
		align-items: center;
		justify-content: flex-end;
		min-height: 28px;
		padding: 3px 10px;
		color: var(--fg);
	}
</style>
