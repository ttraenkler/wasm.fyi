<script lang="ts" module>
	import type { TipCard } from '$lib/tip';

	export type MatrixGroupCell = {
		text: string;
		tip?: string;
		lazyTip?: () => TipCard;
	};
</script>

<script lang="ts">
	import { lazyTipCard } from '$lib/tip';

	let {
		name,
		count = '',
		open,
		cells,
		align = 'right',
		skeletonCols = 0,
		rowIndex,
		ontoggle,
		measure
	}: {
		name: string;
		count?: string;
		open: boolean;
		cells: MatrixGroupCell[];
		align?: 'right' | 'center';
		skeletonCols?: number;
		rowIndex?: number;
		ontoggle: () => void;
		measure?: (node: HTMLElement) => { destroy?: () => void } | void;
	} = $props();

	function maybeMeasure(node: HTMLElement) {
		return measure ? measure(node) : undefined;
	}

	function maybeLazyTip(node: HTMLElement, fn?: () => TipCard) {
		if (!fn) return undefined;
		return lazyTipCard(node, fn);
	}
</script>

<tr class="sec" use:maybeMeasure aria-rowindex={rowIndex}>
	<td class="stick grp">
		<button class="grp-btn" aria-expanded={open} onclick={ontoggle}>
			<span class="mono caret">{open ? '▾' : '▸'}</span><span class="w6">{name}</span>{#if count}<span class="small fg3 cnt">{count}</span>{/if}
		</button>
	</td>
	{#each cells as cell, k (k)}
		<td
			class="mono small fg2 gcell"
			class:r={align === 'right'}
			class:c={align === 'center'}
			data-tip-card={cell.tip}
			use:maybeLazyTip={cell.lazyTip}
		>{cell.text}</td>
	{/each}
	{#if skeletonCols > 0}
		{#each { length: skeletonCols } as _, k (k)}<td class="gcell"></td>{/each}
	{/if}
</tr>

<style>
	td.stick.grp {
		background: var(--bg3);
		padding: 4px 12px;
		overflow: hidden;
	}
	.grp-btn {
		display: flex;
		gap: 8px;
		align-items: baseline;
		text-align: left;
		width: 100%;
		min-width: 0;
		overflow: hidden;
		white-space: nowrap;
	}
	.caret {
		width: 10px;
		flex-shrink: 0;
	}
	.w6 {
		font-weight: 600;
		flex-shrink: 0;
	}
	.cnt {
		overflow: hidden;
		text-overflow: ellipsis;
		min-width: 0;
	}
	.gcell {
		padding: 4px 10px;
		background: var(--bg3);
	}
	.c {
		text-align: center;
	}
	@media (max-width: 720px) {
		td.stick.grp {
			padding: 5px 10px;
		}
		.grp-btn {
			display: grid;
			grid-template-columns: 10px minmax(0, 1fr);
			column-gap: 6px;
			text-align: left;
		}
		.cnt {
			display: none;
		}
		.gcell {
			padding: 4px 8px;
		}
	}
</style>
