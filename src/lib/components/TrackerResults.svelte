<script lang="ts">
	import { onMount } from 'svelte';
	import { FEATURE_ROWS } from '$lib/data/features';

	const repository = 'https://github.com/wasm-fyi/tracker';
	const feed = 'https://raw.githubusercontent.com/wasm-fyi/tracker/results/latest.json';
	const statuses: Record<string, string> = {
		reported: 'Reported',
		'setup-error': 'Setup error',
		'build-error': 'Build error',
		'probe-error': 'Probe error',
		timeout: 'Timed out',
		disabled: 'Registry disabled',
		'not-run': 'No capture'
	};

	type Outcome = 'pass' | 'fail' | 'unsupported' | 'error';
	type Row = {
		key: string;
		target: string;
		platform: string;
		status: string;
		phase?: string;
		runtime_version?: string;
		release?: { version?: string; note?: string };
		detail?: string;
		report?: { version: string; cases: Record<string, { status: Outcome }> };
	};
	type Snapshot = {
		schema: 1;
		scope: 'full';
		generated_at: string;
		run_id: string;
		source_revision: string;
		cases: Record<string, { feature: string }>;
		results: Row[];
	};

	let snapshot = $state<Snapshot | null>(null);
	let message = $state('Loading daily results…');
	let nativePlatform = $state('');
	let proposal = $state('');
	const platforms = $derived([...new Set(snapshot?.results.map((row) => row.platform))].sort());
	const features = $derived([...new Set(Object.values(snapshot?.cases ?? {}).map((item) => item.feature))].sort());
	const selectedCases = $derived(Object.entries(snapshot?.cases ?? {})
		.filter(([, item]) => !proposal || item.feature === proposal).map(([id]) => id));
	const table = $derived(snapshot?.results.filter((row) => !nativePlatform || row.platform === nativePlatform).map((row) => {
		const counts: Record<Outcome, number> = { pass: 0, fail: 0, unsupported: 0, error: 0 };
		if (row.report) {
			for (const id of selectedCases) {
				const outcome = row.report.cases[id]?.status;
				if (outcome) counts[outcome]++;
			}
		}
		return { row, counts };
	}) ?? []);

	onMount(() => {
		const controller = new AbortController();
		void (async () => {
			try {
				const response = await fetch(feed, { signal: controller.signal });
				if (response.status === 404) {
					message = 'The first full snapshot is pending.';
					return;
				}
				if (!response.ok) throw new Error('Snapshot request failed');
				const data: Snapshot = await response.json();
				if (data.schema !== 1 || data.scope !== 'full' || !/^\d+$/.test(data.run_id) ||
					!/^[a-f0-9]{40}$/.test(data.source_revision) || !Number.isFinite(Date.parse(data.generated_at)) ||
					!data.cases || !Array.isArray(data.results)) {
					throw new Error('Invalid Tracker snapshot');
				}
				snapshot = data;
				nativePlatform = data.results.some((row) => row.platform === 'linux/amd64') ? 'linux/amd64' : '';
			} catch {
				if (!controller.signal.aborted) message = 'Daily results are temporarily unavailable.';
			}
		})();
		return () => controller.abort();
	});
</script>

<section id="daily-conformance" aria-labelledby="daily-conformance-title">
	<h2 id="daily-conformance-title">Daily conformance</h2>
	<p class="fg2">
		<a href={repository}>Tracker</a> runs feature probes on native hosts using each backend’s registered configuration.
		{#if snapshot}
			<a href={repository + '/actions/runs/' + snapshot.run_id}>Run and logs</a> ·
			<a href={repository + '/tree/results'}>Snapshot and attestation</a> ·
			<a href={'https://github.com/wasm-fyi/wasm.fyi/tree/' + snapshot.source_revision}>Registry {snapshot.source_revision.slice(0, 8)}</a>
		{/if}
	</p>
	{#if snapshot}
		<p class="fg2">
			Latest run <time datetime={snapshot.generated_at}>{snapshot.generated_at.slice(0, 10)} UTC</time>
			{#if Date.now() - Date.parse(snapshot.generated_at) > 3 * 86400_000}<strong> · Stale snapshot</strong>{/if}
		</p>
		<div class="filters">
			<label>
				Platform
				<select bind:value={nativePlatform}>
					<option value="">All platforms</option>
					{#each platforms as value (value)}<option {value}>{value}</option>{/each}
				</select>
			</label>
			<label>
				Feature
				<select bind:value={proposal}>
					<option value="">All probes</option>
					{#each features as value (value)}
						<option {value}>{FEATURE_ROWS.find((row) => row.id === value)?.name ?? value}</option>
					{/each}
				</select>
			</label>
		</div>
		<div class="tracker-scroll">
			<table>
				<thead>
					<tr><th scope="col">Backend</th><th scope="col">Platform</th><th scope="col">Version</th><th scope="col">Status</th><th scope="col">Pass</th><th scope="col">Rejected</th><th scope="col">Failed</th><th scope="col">Error</th></tr>
				</thead>
				<tbody>
					{#each table as { row, counts } (row.key)}
						<tr>
							<th scope="row">{row.target}</th>
							<td>{row.platform}</td>
							<td class="version" title={row.release?.note ?? row.runtime_version ?? row.report?.version}>
								{(row.runtime_version ?? row.report?.version) || '—'}
								{#if row.release?.version && !((row.runtime_version ?? row.report?.version) || '').includes(row.release.version)}
									<small class="fg2">Selected {row.release.version}</small>
								{/if}
							</td>
							<td title={row.detail}>{statuses[row.status] ?? row.status}{row.phase ? ' · ' + row.phase : ''}</td>
							<td>{row.report ? counts.pass : '—'}</td>
							<td>{row.report ? counts.unsupported : '—'}</td>
							<td>{row.report ? counts.fail : '—'}</td>
							<td>{row.report ? counts.error : '—'}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{:else}
		<p class="fg2" role="status">{message}</p>
	{/if}
</section>

<style>
	section { margin: 28px 0; }
	h2 { font-size: 16px; margin: 0 0 8px; }
	p, label, table { font-size: 12px; }
	.filters { display: flex; flex-wrap: wrap; gap: 12px; margin: 10px 0; }
	select { border: 1px solid var(--line2); background: var(--bg3); color: var(--fg); padding: 4px; }
	.tracker-scroll { overflow-x: auto; max-height: 480px; }
	table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
	th, td { padding: 5px 8px; border-bottom: 1px solid var(--line2); text-align: left; white-space: nowrap; }
	thead { position: sticky; top: 0; background: var(--bg3); }
	.version { max-width: 200px; overflow: hidden; text-overflow: ellipsis; }
	.version small { display: block; }
</style>
