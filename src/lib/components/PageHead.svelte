<script lang="ts">
	import type { Snippet } from 'svelte';

	let { title, id, sub }: { title: string; id?: string; sub?: Snippet } = $props();
</script>

<div class="head" {id}>
	<h1>{title}</h1>
	{#if sub}<span class="s12 fg3 sub">{@render sub()}</span>{/if}
</div>

<style>
	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 6px 14px;
	}
	h1 {
		font-size: 18px;
		font-weight: 600;
	}
	.s12 {
		font-size: 12px;
	}
	.sub {
		max-width: 820px;
	}
</style>
