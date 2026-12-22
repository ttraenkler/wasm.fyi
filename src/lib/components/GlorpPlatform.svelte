<script lang="ts">
	import Seg from './Seg.svelte';

	let { platforms, platform, onchange }: {
		platforms: string[];
		platform: string;
		onchange: (selected: string) => void;
	} = $props();

	const options = $derived(platforms.map((p): [string, string] => [p, p]));
</script>

{#if platforms.length > 1}
	<div class="glorp-plat">
		<Seg label="Glorp platform" {options} value={platform} onselect={onchange} />
	</div>
{:else if platform}
	<span class="mono micro fg3">{platform}</span>
{/if}

<style>
	.glorp-plat {
		width: 100%;
	}
	.glorp-plat :global(.seg) {
		display: flex;
		width: 100%;
	}
	.glorp-plat :global(.seg button) {
		flex: 1 1 0;
		text-align: center;
	}
</style>
