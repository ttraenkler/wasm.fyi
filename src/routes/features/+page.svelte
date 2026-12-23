<script lang="ts">
	import { apiView } from '$lib/api/controller.svelte';
	import { tipCard } from '$lib/tip';
	import PageHead from '$lib/components/PageHead.svelte';
	import MatrixTable from '$lib/components/MatrixTable.svelte';
	import MatrixGroupRow from '$lib/components/MatrixGroupRow.svelte';
	import PlugIcon from '$lib/components/PlugIcon.svelte';
	import FlagIcon from '$lib/components/FlagIcon.svelte';
	import FeatureLeaders from '$lib/components/FeatureLeaders.svelte';
	import FeatureCorpora from '$lib/components/FeatureCorpora.svelte';
	import FeaturePerfMatrix from '$lib/components/FeaturePerfMatrix.svelte';
	import TrackerResults from '$lib/components/TrackerResults.svelte';
	import { siteHref } from '$lib/links';
	import { FEATURE_ROWS } from '$lib/data/features';
	import { FEATURE_CFG } from '$lib/data/runtimes';
	import { declaredFeature, hideWagoInUI } from '$lib/data/adapters';
	import { heatPassRate } from '$lib/heat';
	import { ST } from '$lib/data/status';
	import { featureContracts } from '$lib/model';
	import { ui } from '$lib/state.svelte';
	import { declaredSupportCell, engineFeatureVersions, runtimeFeatureTrack, pluginSupportEvidence } from '$lib/support';

	const corpusCount = (family: string) => new Set(featureContracts(family).map((w) => w.id.split('/')[2])).size;
	let expandedCorpora = $state<Record<string, boolean>>({});
	let sortBy = $state<{ id: string; dir: 1 | -1 } | null>(null);
	const sortClick = (id: string) => {
		sortBy = sortBy && sortBy.id === id ? (sortBy.dir > 0 ? { id, dir: -1 } : null) : { id, dir: 1 };
	};
	const channels = ['stable', 'development'] as const;

	// ── Feature Testing & Support Matrix (testing only, no performance) ────
	const shortVer = (v?: string) =>
		v
			?.replace(/\/source-.*/, '')
			.replace(/^[^@\s]+@([a-f0-9]{7,12})[a-f0-9]*$/i, '$1')
			.replace(/^([a-f0-9]{10,12})[a-f0-9]{28,}$/, '$1')
			.replace(/^Node (.*?) \/ V8 .*/, 'Node $1') || '';

	const engines = $derived(
		FEATURE_CFG.filter((c) => {
			if ((c.rt === 'wago' && hideWagoInUI()) || ui.scope.hide[c.id]) return false;
			const hasMeasured = channels.some((ch) => engineFeatureVersions(c.rt, ui.scope, ch, c.id).length > 0);
			const isPrimary = FEATURE_CFG.find((x) => x.rt === c.rt)?.id === c.id;
			const hasDeclared = isPrimary && FEATURE_ROWS.some((f) => Boolean(declaredFeature(c.rt, f.id)));
			return hasMeasured || hasDeclared;
		}).map((c) => ({
			id: c.id,
			rt: c.rt,
			be: c.be,
			col: c.col,
			hollow: c.hollow,
			pattern: c.pattern,
			isPrimary: FEATURE_CFG.find((x) => x.rt === c.rt)?.id === c.id,
			release: shortVer(engineFeatureVersions(c.rt, ui.scope, 'stable', c.id)[0]),
			main: shortVer(engineFeatureVersions(c.rt, ui.scope, 'development', c.id)[0]),
			tip: `Click to sort · drag to move · Alt+←/→\nlatest ${shortVer(engineFeatureVersions(c.rt, ui.scope, 'stable', c.id)[0]) || shortVer(engineFeatureVersions(c.rt, ui.scope, 'development', c.id)[0]) || 'declared only'}`
		}))
	);

	type Engine = (typeof engines)[number];
	type CompatView = { text: string; bg: string; color: string; full: boolean; score: number; isPlugin?: boolean; isFlag?: boolean; tip: string; href?: string; open?: () => void };

	function declaredView(f: (typeof FEATURE_ROWS)[number], e: Engine): CompatView | null {
		const decl = declaredFeature(e.rt, f.id, e.be);
		if (!decl) return null;
		const d = declaredSupportCell(decl);
		const stats: [string, string][] = [];
		if (decl.flag) stats.push(['flag', decl.flag]);
		if (decl.plugin) stats.push(['plugin', decl.plugin]);
		if (decl.since) stats.push(['since', decl.since]);
		if (decl.tracking) stats.push(['tracking', decl.tracking]);
		const isPlugin = decl.status === 'plugin';
		const isFlag = decl.status === 'flag';
		const score =
			decl.status === 'default'
				? 4
				: decl.status === 'flag'
					? 3.2
					: decl.status === 'plugin'
						? 3
						: decl.status === 'partial'
							? 2.5
							: decl.status === 'in-progress'
								? 1.5
								: decl.status === 'unsupported'
									? 1
									: 0.5;
		return {
			text: isPlugin || isFlag ? '' : d.glyph,
			bg: d.bg,
			color: d.color,
			full: false,
			score,
			isPlugin,
			isFlag,
			tip: tipCard({
				title: f.name,
				who: { rt: e.rt, be: e.be, col: e.col, hollow: e.hollow, pattern: e.pattern, ver: e.release },
				value: d.label.replace(/\s*\(declared\)$/i, ''),
				heat: d.bg === 'transparent' ? '' : d.bg,
				sub: 'declared',
				stats,
				note: decl.note || ''
			})
		};
	}

	function compatView(f: (typeof FEATURE_ROWS)[number], e: Engine, contracts: number): CompatView {
		const plugin = e.isPrimary ? pluginSupportEvidence(f.id, ui.scope.machine, e.rt) : undefined;
		if (plugin) {
			const allPassed = plugin.official && plugin.total > 0 && plugin.passed === plugin.total;
			const ratio = plugin.official && plugin.total ? plugin.passed / plugin.total : 0;
			const bg = plugin.official && plugin.total ? heatPassRate(plugin.passed, plugin.total) : 'transparent';
			const issues = [plugin.failed ? `${plugin.failed} failed` : '', plugin.skipped ? `${plugin.skipped} skipped` : ''].filter(Boolean).join(' · ');
			return {
				text: '',
				bg,
				color: plugin.official ? 'var(--fg)' : 'var(--fg3)',
				full: allPassed,
				score: plugin.official ? 2 + ratio * 2 : 0,
				isPlugin: true,
				href: plugin.official ? plugin.evidence : undefined,
				tip: tipCard({
					title: f.name,
					who: { rt: e.rt, be: 'plugin', col: e.col, hollow: e.hollow, pattern: e.pattern, ver: shortVer(plugin.version) },
					value: plugin.official ? `${plugin.passed}/${plugin.total} passed` : 'Unmeasured',
					heat: bg === 'transparent' ? '' : bg,
					sub: plugin.official ? (issues || `${Math.round(ratio * 100)}%`) : 'plugin',
					action: plugin.official ? 'open suite evidence' : ''
				})
			};
		}

		const decl = declaredFeature(e.rt, f.id);
		const fallbackDeclared = () =>
			declaredView(f, e) ?? {
				text: ST.nm[0],
				bg: 'transparent',
				color: 'var(--fg3)',
				full: false,
				score: 0,
				tip: tipCard({
					title: f.name,
					who: { rt: e.rt, be: e.be, col: e.col, hollow: e.hollow, pattern: e.pattern },
					value: 'Not tested'
				})
			};

		if (!contracts) return fallbackDeclared();

		const rel = runtimeFeatureTrack(e.rt, f, ui.scope, 'stable', undefined, e.id);
		const main = runtimeFeatureTrack(e.rt, f, ui.scope, 'development', undefined, e.id);
		if (rel.text === 'Node host API · unmeasured') return fallbackDeclared();
		const track = rel.configurations.length ? rel : main.configurations.length ? main : null;
		if (!track) return fallbackDeclared();

		const best = track.configurations.filter((c) => c.pass === track.pass).sort((a, b) => a.failed - b.failed)[0];
		const measured = track.expected > 0 && (best?.missing ?? 0) < track.expected;
		const allPassed = track.expected > 0 && track.pass === track.expected;
		const partial = track.pass > 0 && track.pass < track.expected;
		const nonePassed = track.pass === 0;
		const claimed = nonePassed && (best?.failed ?? 0) > 0;
		const declMeta = decl ? declaredSupportCell(decl) : null;
		const ratio = track.expected ? track.pass / track.expected : 0;
		const pct = Math.round(ratio * 100);
		const ratioText = `${track.pass}/${track.expected}`;

		// When all spec tests were rejected in default mode (not a wrong-result failure),
		// surface rich declared statuses (flag, plugin, in-progress, not-planned) if declared.
		const useDeclaredBadge =
			nonePassed &&
			!claimed &&
			decl &&
			(decl.status === 'flag' || decl.status === 'plugin' || decl.status === 'in-progress' || decl.status === 'not-planned' || decl.status === 'na');

		// Background color strictly reflects test pass percentage using the Benchmarks heatmap scale.
		const bg = measured ? heatPassRate(track.pass, track.expected) : 'transparent';
		const isPlugin = Boolean((useDeclaredBadge && decl?.status === 'plugin') || (!nonePassed && decl?.status === 'plugin'));
		const isFlag = Boolean(useDeclaredBadge && decl?.status === 'flag');
		const reasons = track.detail.split('\n').filter((l) => l && !/ passed, /.test(l)).slice(0, 2);
		const stats: [string, string][] =
			track.configurations.length > 1
				? track.configurations.map((c): [string, string] => [c.backend, `${c.pass}/${c.total}`])
				: [];
		if (decl) {
			if (decl.flag) stats.push(['flag', decl.flag]);
			if (decl.plugin) stats.push(['plugin', decl.plugin]);
			if (decl.tracking) stats.push(['tracking', decl.tracking]);
		}
		const issueParts = best
			? [best.failed ? `${best.failed} failed` : '', best.skipped ? `${best.skipped} unsupported` : '', best.missing ? `${best.missing} not run` : ''].filter(Boolean)
			: [];
		const tipSub = useDeclaredBadge
			? `${ratioText} default`
			: allPassed
				? '100%'
				: partial
					? `${pct}% · ${issueParts.join(' · ')}`
					: issueParts.join(' · ');

		return {
			text: allPassed
				? isPlugin
					? ''
					: '✓'
				: partial
					? isPlugin
						? ''
						: '~'
					: claimed
						? '✕'
						: useDeclaredBadge
							? isPlugin || isFlag
								? ''
								: declMeta!.glyph
							: measured
								? '✕'
								: ST.nm[0],
			bg,
			color: allPassed || partial || claimed
				? 'var(--fg)'
				: useDeclaredBadge
					? declMeta!.color
					: measured
						? 'var(--fg2)'
						: 'var(--fg3)',
			full: allPassed,
			score: allPassed ? 5 : partial ? 3 + ratio : useDeclaredBadge ? 2 : measured ? 1 : 0,
			isPlugin,
			isFlag,
			open: () => (ui.drawer = { type: 'support', fam: f.id, c: e.id, channel: track === rel ? 'stable' : 'development', peers: engines.map((x) => x.id) }),
			tip: tipCard({
				title: f.name,
				who: { rt: e.rt, be: e.be, col: e.col, hollow: e.hollow, pattern: e.pattern, ver: shortVer(track.version) },
				value: useDeclaredBadge ? declMeta!.label : `${ratioText} passed`,
				heat: bg === 'transparent' ? '' : bg,
				sub: tipSub,
				stats,
				points: reasons,
				note: decl?.note || '',
				action: 'view spec tests'
			})
		};
	}

	const compatGroups = $derived.by(() => {
		const q = ui.q.trim().toLowerCase();
		const matchesQuery = (f: (typeof FEATURE_ROWS)[number]) =>
			!q ||
			f.name.toLowerCase().includes(q) ||
			f.id.toLowerCase().includes(q) ||
			f.g.toLowerCase().includes(q) ||
			featureContracts(f.id).some((w) => w.id.toLowerCase().includes(q) || (w.purpose || '').toLowerCase().includes(q));
		return [...new Set(FEATURE_ROWS.map((f) => f.g))]
			.map((g) => {
				let rows = FEATURE_ROWS.filter((f) => f.g === g && matchesQuery(f)).map((f) => {
					const contracts = featureContracts(f.id).length;
					return {
						f,
						contracts,
						cells: engines.map((e) => compatView(f, e, contracts))
					};
				});
				if (sortBy) {
					const colIdx = engines.findIndex((e) => e.id === sortBy!.id);
					if (colIdx >= 0) {
						const dir = sortBy.dir;
						rows = [...rows].sort((a, b) => (b.cells[colIdx].score - a.cells[colIdx].score) * dir);
					}
				}
				const measuredRows = rows.filter((r) => r.contracts);
				return {
					g,
					rows,
					open: !ui.collapsed['feat:' + g],
					cells: engines.map((e, k) => {
						const full = measuredRows.filter((r) => r.cells[k].full).length;
						return {
							text: measuredRows.length ? `${full}/${measuredRows.length}` : '—',
							tip: tipCard({
								title: g,
								who: { rt: e.rt, be: e.be, col: e.col, hollow: e.hollow, pattern: e.pattern, ver: e.release },
								value: `${full}/${measuredRows.length} passed`,
								sub: 'feature families'
							})
						};
					})
				};
			})
			.filter((grp) => grp.rows.length > 0);
	});
</script>

<svelte:head>
	<title>Features · wasm.fyi</title>
</svelte:head>

<PageHead title="Features">
	{#snippet sub()}
		Latest-runtime spec conformance tests and declared support from <code>engines/*/manifest.json</code> (with optional per-backend overrides), cross-referenced with webassembly.org/features.
	{/snippet}
</PageHead>

<FeatureLeaders cols={engines.map((e) => e.id)} />

{#if ui.q}
	<div class="row">
		<button class="chip" onclick={() => (ui.q = '')} data-tip="Clear search">“{ui.q}” ✕</button>
	</div>
{/if}

<div class="phase-note" id="features-matrix">
	<span class="sym-ok">✓</span> supported · <code>~</code> partial · <code>✕</code> unsupported / failed · <span class="plug-inline"><FlagIcon size={11} /></span> flag · <span class="plug-inline"><PlugIcon size={11} /></span> plugin · <code>◌</code> in progress · <code>·</code> not planned · <code>n/a</code> not applicable — cell background reflects test pass rate (green ↔ red); click headers to sort, drag to reorder.
</div>

<MatrixTable
	label="Feature"
	cols={engines}
	dragGroup="feature-cols"
	{sortBy}
	onsort={(c) => sortClick(c.id)}
	align="center"
	labelWidth="260px"
	skeleton={!apiView.ready}
>
	{#each compatGroups as g (g.g)}
		<MatrixGroupRow
			name={g.g}
			open={g.open}
			cells={g.cells}
			align="center"
			skeletonCols={!apiView.ready ? 8 : 0}
			ontoggle={() => (ui.collapsed = { ...ui.collapsed, ['feat:' + g.g]: g.open })}
		/>
		{#if g.open}
			{#each g.rows as r (r.f.id)}
				<tr>
					<td class="stick item">
						<div class="item-line">
							{#if corpusCount(r.f.id) >= 1}<button class="corpus-toggle mono" aria-label={`${expandedCorpora[r.f.id] ? 'Hide' : 'Show'} tests for ${r.f.name}`} aria-expanded={!!expandedCorpora[r.f.id]} onclick={() => (expandedCorpora[r.f.id] = !expandedCorpora[r.f.id])}>{expandedCorpora[r.f.id] ? '▾' : '▸'}</button>{/if}
							{#if r.f.page}<a class="name" href={siteHref(`/${r.f.page}`)} data-tip="Open the {r.f.name} page: status, toolchains and spec tests">{r.f.name}</a>{:else if r.f.url}<a class="name" href={r.f.url} target="_blank" rel="noopener" data-tip="Open the official {r.f.name} specification">{r.f.name}<span class="ext-mark" aria-label="(opens in a new tab)">↗</span></a>{:else}<span class="name">{r.f.name}</span>{/if}
						</div>
					</td>
					{#each r.cells as x, k (k)}
						<td class="p0" style:background={x.bg}>
							{#if x.href}
								<a class="cellbtn wcell" href={x.href} style:color={x.color} data-tip-card={x.tip}>
									<span class="sym nowrap plug-val"><PlugIcon size={13} /></span>
								</a>
							{:else if x.open}
								<button class="cellbtn wcell" style:color={x.color} onclick={x.open} data-tip-card={x.tip}>
									<span class="sym nowrap plug-val" class:sym-na={x.text === 'n/a'}>{#if x.isPlugin}<PlugIcon size={13} />{:else if x.isFlag}<FlagIcon size={13} />{/if}{#if x.text}{x.text}{/if}</span>
								</button>
							{:else}
								<div class="wcell" style:color={x.color} data-tip-card={x.tip}>
									<span class="sym nowrap plug-val" class:sym-na={x.text === 'n/a'}>{#if x.isPlugin}<PlugIcon size={13} />{:else if x.isFlag}<FlagIcon size={13} />{/if}{#if x.text}{x.text}{/if}</span>
								</div>
							{/if}
						</td>
					{/each}
					{#if !apiView.ready}{#each { length: 8 } as _, k (k)}<td class="skel-cell" aria-hidden="true"><span class="skel" style:width="{26 + ((k * 7) % 16)}px"></span></td>{/each}{/if}
				</tr>
				{#if expandedCorpora[r.f.id]}<FeatureCorpora family={r.f.id} ids={engines.map((e) => e.id)} />{/if}
			{/each}
		{/if}
	{/each}
</MatrixTable>

<div class="feat-legend small" aria-label="Feature support legend">
	<span><strong class="fg">✓</strong> supported</span>
	<span><strong class="fg">~</strong> partial</span>
	<span><strong class="fg2">✕</strong> unsupported / failed</span>
	<span class="plug-inline"><FlagIcon size={11} /> flag</span>
	<span class="plug-inline"><PlugIcon size={11} /> plugin</span>
	<span><strong class="fg3">◌</strong> in progress</span>
	<span><strong class="fg3">·</strong> not planned</span>
	<span><span class="mono fg3">n/a</span> not applicable</span>
	<span><strong class="fg3">–</strong> not tested</span>
</div>

<div class="note">
	Fast single-shot spec conformance tests with exact oracles and trap assertions, not full official WebAssembly spec test-suite certification. Engine maintainers can declare <code>default</code>, <code>flag</code>, <code>plugin</code>, <code>partial</code>, <code>in-progress</code>, <code>unsupported</code>, or <code>not-planned</code> support in <code>engines/&lt;engine&gt;/manifest.json</code> (and per-backend overrides in <code>backends/&lt;backend&gt;.json</code>). See <a href="/api/v1/features.json">/api/v1/features.json</a>.
</div>

<FeaturePerfMatrix />

<TrackerResults />

<style>
	.chip {
		border: 1px solid var(--line2);
		background: var(--bg3);
		padding: 2px 8px;
		font-size: 12px;
	}
	.phase-note {
		font-size: 12px;
		color: var(--fg2);
		border-left: 2px solid var(--line2);
		padding-left: 10px;
	}
	.corpus-toggle {
		font-size: 12px;
		width: 14px;
		flex-shrink: 0;
		color: var(--fg2);
	}
	.item {
		padding: 5px 12px;
	}
	.item-line {
		display: grid;
		grid-template-columns: 14px minmax(0, 1fr);
		column-gap: 6px;
		align-items: center;
	}
	.item-line > :not(.corpus-toggle) {
		grid-column: 2;
	}
	.name {
		font-size: 12.5px;
		color: var(--fg);
		text-decoration: none;
	}
	a.name:hover {
		text-decoration: underline;
	}
	.wcell {
		display: flex;
		align-items: center;
		justify-content: center;
		padding: 4px 8px;
		min-height: 32px;
		width: 100%;
		box-sizing: border-box;
		text-decoration: none;
	}
	.sym {
		font-size: 14px;
		font-weight: 600;
		line-height: 1;
	}
	.sym-na {
		font-size: 11px;
		font-weight: 500;
		font-family: var(--mono);
	}
	.sym-ok {
		color: var(--fg);
		font-weight: 600;
	}
	.feat-legend {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 14px;
		font-size: 12px;
		color: var(--fg2);
	}
	.fg {
		color: var(--fg);
	}
	.ext-mark {
		margin-left: 3px;
		font-size: 10px;
		color: var(--fg3);
		text-decoration: none;
		display: inline-block;
	}
	.plug-val,
	.plug-inline {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 4px;
		vertical-align: middle;
	}
	@media (max-width: 720px) {
		.item {
			padding: 5px 10px;
			line-height: 1.3;
		}
		.wcell {
			padding: 4px 6px;
			min-height: 30px;
		}
	}
	.skel-cell {
		padding: 5px 10px;
		text-align: center;
	}
</style>
