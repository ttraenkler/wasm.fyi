<script lang="ts">
	import { onMount } from 'svelte';
	import { getAdapter } from '$lib/data/adapters';
	import { glorpFeed, loadGlorpFeed } from '$lib/api/glorp-feed.svelte';
	import { glorpPlatforms, glorpRunLink } from '$lib/api/glorp-results';
	import GlorpScores from './GlorpScores.svelte';
	import GlorpPlatform from './GlorpPlatform.svelte';

	let { runtime, target, compact = false }: { runtime: string; target?: string; compact?: boolean } = $props();

	let selected = $state('');
	const candidates = $derived(glorpFeed.snapshot?.results.filter((row) =>
		row.runtime === runtime && (!compact || row.target === target)) ?? []);
	const platforms = $derived(glorpPlatforms(candidates));
	const platform = $derived(platforms.includes(selected) ? selected : platforms[0] ?? '');
	const rows = $derived(candidates.filter((row) => row.platform === platform));
	const backendName = (id: string) => getAdapter(runtime)?.backends?.find((backend) => backend.id === id)?.name ?? id;

	onMount(() => { void loadGlorpFeed(); });
</script>

<div class="glorp">
	<div class="context">
		{#if glorpFeed.snapshot}
			<a class="link small" href={glorpRunLink(glorpFeed.snapshot)} title={`Corpus ${glorpFeed.snapshot.corpus_revision} · ${glorpFeed.snapshot.generated_at}`}>Tracker run ↗</a>
		{/if}
		<GlorpPlatform {platforms} {platform} onchange={(value) => selected = value} />
	</div>
	{#if rows.length}
		{#if !compact}<p class="small fg3">Percentages use attempted workloads. Unrun workloads are counted separately.</p>{/if}
		{#each rows as row (row.target)}
			<div class="result">
				<p class="small fg3">
					{backendName(row.target.slice(runtime.length + 1))}{row.runtime_version ? ` · ${row.runtime_version}` : ''}
					{#if row.status !== 'reported' && row.status !== 'reused'} · {row.status.replaceAll('-', ' ')}{/if}
				</p>
				<GlorpScores {row} breakdown />
			</div>
		{/each}
	{:else if glorpFeed.status === 'error'}
		<p class="small fg3">Glorp results unavailable. <button class="link" onclick={loadGlorpFeed}>Retry</button></p>
	{:else if glorpFeed.snapshot}
		<p class="small fg3">No Glorp result for this {compact ? 'backend' : 'runtime'}.</p>
	{:else}
		<p class="small fg3">Loading Glorp results…</p>
	{/if}
</div>

<style>
	.context { display: flex; flex-direction: column; align-items: stretch; gap: 6px; }
	.context a { width: fit-content; }
	.context:empty { display: none; }
	.result { margin-top: 0.6rem; }
	p { margin: 0.4rem 0; }
</style>
