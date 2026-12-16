<script lang="ts" module>
	import type { MarkerPattern } from '$lib/data/types';

	export type MatrixCol = {
		id: string;
		rt: string;
		be: string;
		col: string;
		hollow: boolean;
		pattern?: MarkerPattern;
		tip?: string;
	};
</script>

<script lang="ts">
	import type { Snippet } from 'svelte';
	import { engineDrag } from '$lib/engine-drag';
	import { pinHead } from '$lib/pin-head';
	import Swatch from './Swatch.svelte';

	let {
		label,
		cols,
		dragGroup,
		sortBy = null,
		onsort,
		align = 'right',
		labelWidth = '280px',
		skeleton = false,
		busy = false,
		rowCount,
		observe,
		children
	}: {
		label: string;
		cols: MatrixCol[];
		dragGroup: string;
		sortBy?: { id: string; dir: 1 | -1 } | null;
		onsort?: (col: MatrixCol) => void;
		align?: 'right' | 'center';
		labelWidth?: string;
		skeleton?: boolean;
		busy?: boolean;
		rowCount?: number;
		observe?: (node: HTMLElement) => { destroy?: () => void } | void;
		children: Snippet;
	} = $props();

	function maybeObserve(node: HTMLElement) {
		return observe ? observe(node) : undefined;
	}
</script>

<div class="tbl-wrap scroll" use:maybeObserve use:pinHead aria-busy={busy}>
	<table
		class="mx wl-table"
		class:align-center={align === 'center'}
		aria-rowcount={rowCount}
		style:--wl-w={labelWidth}
		style:min-width="calc(var(--wl-w) + {Math.max(cols.length || 8, 6)} * 104px)"
	>
		<!-- Fixed layout: widths come from the columns, not whichever rows are rendered. -->
		<colgroup>
			<col class="wl-col" />
			{#each cols as c (c.id)}<col />{/each}
			{#if !cols.length && skeleton}
				{#each { length: 8 } as _, k (k)}<col />{/each}
			{/if}
		</colgroup>
		<thead>
			<tr>
				<th class="stick th-label wl">{label}</th>
				{#each cols as c (c.id)}
					{@const mark = sortBy?.id === c.id ? (sortBy.dir > 0 ? '↑' : '↓') : ''}
					<th class="colh" use:engineDrag={{ id: c.id, group: dragGroup }}>
						<button
							class="sort"
							onclick={() => onsort?.(c)}
							aria-label="Sort by {c.rt} {c.be}"
							data-tip={c.tip || 'Click to sort · drag to move · Alt+←/→'}
						>
							<span class="rtn"><Swatch marker={c} />{c.rt}{#if mark}<span class="small fg3">{mark}</span>{/if}</span>
							<span class="mono micro fg3">{c.be || '—'}</span>
						</button>
					</th>
				{/each}
				{#if !cols.length && skeleton}
					{#each { length: 8 } as _, k (k)}
						<th class="colh" aria-hidden="true"><span class="skel" style:width="{48 + ((k * 13) % 24)}px"></span></th>
					{/each}
				{/if}
			</tr>
		</thead>
		<tbody aria-busy={skeleton}>
			{@render children()}
		</tbody>
	</table>
</div>

<style>
	.scroll {
		max-height: calc(68vh / var(--zoom, 1));
	}
	.wl-table {
		--wl-w: 280px;
		table-layout: fixed;
		width: 100%;
	}
	.wl-col {
		width: var(--wl-w);
	}
	/* Follows the page's sticky ScopeBar while the page scrolls past the table (see pin-head.ts). */
	table.wl-table thead th {
		position: sticky;
		top: var(--head-top, 0px);
	}
	.colh {
		padding: 4px 10px;
		text-align: right;
	}
	.align-center .colh {
		text-align: center;
	}
	.sort {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		gap: 1px;
		margin-left: auto;
		max-width: 100%;
		min-width: 0;
	}
	.align-center .sort {
		align-items: center;
		margin: 0 auto;
	}
	.sort > span {
		max-width: 100%;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.rtn {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 12px;
	}
	@media (max-width: 720px) {
		.scroll {
			max-height: none;
		}
		.wl-table {
			--wl-w: 200px;
		}
		.colh {
			padding: 6px 8px;
		}
	}
</style>
