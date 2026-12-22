<script lang="ts">
	let { platforms, platform, onchange }: {
		platforms: string[];
		platform: string;
		onchange: (selected: string) => void;
	} = $props();
</script>

{#if platforms.length > 1}
	<label class="small fg3">
		Glorp platform
		<select value={platform} onchange={(event) => onchange(event.currentTarget.value)}>
			{#each platforms as entry (entry)}<option value={entry}>{entry}</option>{/each}
		</select>
	</label>
{:else if platform}
	<span class="small fg3">{platform}</span>
{/if}

<style>
	label { display: inline-flex; align-items: center; gap: 0.4rem; flex-wrap: wrap; }
	select { font: inherit; color: var(--fg); background: var(--bg); border: 1px solid var(--line); border-radius: 4px; padding: 0.2rem 0.35rem; }
</style>
