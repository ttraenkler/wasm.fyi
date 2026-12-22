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
	<Seg label="Glorp platform" {options} value={platform} onselect={onchange} />
{:else if platform}
	<span class="mono micro fg3">{platform}</span>
{/if}
