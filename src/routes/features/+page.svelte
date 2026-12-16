<script lang="ts">
	import { apiView } from '$lib/api/controller.svelte';
	import { tipCard } from '$lib/tip';
	import PlugIcon from '$lib/components/PlugIcon.svelte';
	import FeatureLeaders from '$lib/components/FeatureLeaders.svelte';
	import FeatureCorpora from '$lib/components/FeatureCorpora.svelte';
	import { siteHref } from '$lib/links';
	import Swatch from '$lib/components/Swatch.svelte';
	import { FEATURE_ROWS } from '$lib/data/features';
	import { FEATURE_CFG } from '$lib/data/runtimes';
	import { declaredFeature } from '$lib/data/adapters';
	import { heatPassRate } from '$lib/heat';
	import { ST } from '$lib/data/status';
	import { featureContracts } from '$lib/model';
	import { ui } from '$lib/state.svelte';
	import { declaredSupportCell, engineFeatureVersions, runtimeFeatureTrack, pluginSupportEvidence } from '$lib/support';

	const corpusCount = (family: string) => new Set(featureContracts(family).map((w) => w.id.split('/')[2])).size;
	let expandedCorpora = $state<Record<string, boolean>>({});
	const channels = ['stable', 'development'] as const;

	// ── Feature Testing & Support Matrix (testing only, no performance) ────
	const shortVer = (v?: string) =>
		v
			?.replace(/\/source-.*/, '')
			.replace(/^([a-f0-9]{12})[a-f0-9]{28}$/, '$1')
			.replace(/^Node (.*?) \/ V8 .*/, 'Node $1') || '';

	const engines = $derived(
		FEATURE_CFG.filter((c) => {
			if (ui.scope.hide[c.id]) return false;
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
			main: shortVer(engineFeatureVersions(c.rt, ui.scope, 'development', c.id)[0])
		}))
	);

	type Engine = (typeof engines)[number];
	type CompatView = { text: string; bg: string; color: string; full: boolean; isPlugin?: boolean; tip: string; href?: string; open?: () => void };

	function declaredView(f: (typeof FEATURE_ROWS)[number], e: Engine): CompatView | null {
		const decl = declaredFeature(e.rt, f.id);
		if (!decl) return null;
		const d = declaredSupportCell(decl);
		const stats: [string, string][] = [];
		if (decl.flag) stats.push(['flag', decl.flag]);
		if (decl.plugin) stats.push(['plugin', decl.plugin]);
		if (decl.since) stats.push(['since', decl.since]);
		if (decl.tracking) stats.push(['tracking', decl.tracking]);
		const isPlugin = decl.status === 'plugin';
		return {
			text: isPlugin ? '' : d.glyph,
			bg: 'transparent',
			color: d.color,
			full: false,
			isPlugin,
			tip: tipCard({
				kicker: `Declared support · engines/${e.rt}/features.json`,
				title: f.name,
				who: { rt: e.rt, be: e.be, col: e.col, hollow: e.hollow, pattern: e.pattern, ver: e.release },
				value: d.label,
				stats,
				note: decl.note || d.detail
			})
		};
	}

	function compatView(f: (typeof FEATURE_ROWS)[number], e: Engine, contracts: number): CompatView {
		const plugin = e.isPrimary ? pluginSupportEvidence(f.id, ui.scope.machine, e.rt) : undefined;
		if (plugin) {
			const allPassed = plugin.official && plugin.total > 0 && plugin.passed === plugin.total;
			return {
				text: '',
				bg: plugin.official && plugin.total ? heatPassRate(plugin.passed, plugin.total) : 'transparent',
				color: plugin.official ? 'var(--fg)' : 'var(--fg3)',
				full: allPassed,
				isPlugin: true,
				href: plugin.official ? plugin.evidence : undefined,
				tip: tipCard({
					kicker: 'Feature testing · plugin',
					title: f.name,
					who: { rt: e.rt, be: 'plugin', col: e.col, hollow: e.hollow, pattern: e.pattern, ver: plugin.version },
					value: plugin.official ? `${plugin.passed}/${plugin.total} (${Math.round((plugin.passed / plugin.total) * 100)}%)` : 'unmeasured',
					sub: plugin.official ? `${plugin.failed} failed · ${plugin.skipped} skipped` : '',
					note: plugin.official ? `${plugin.scope || 'Official upstream suite'}; skips count toward the total.` : 'Official suite not collected for this feature on this host.',
					action: 'open the suite evidence'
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
				tip: tipCard({
					kicker: 'Feature testing',
					title: f.name,
					who: { rt: e.rt, be: e.be, col: e.col, hollow: e.hollow, pattern: e.pattern },
					value: 'not tested',
					note: contracts ? 'No feature test snapshot collected for this engine yet.' : 'Self-declared only (no black-box spec test).'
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
		const pct = track.expected ? Math.round((track.pass / track.expected) * 100) : 0;
		const ratioText = `${track.pass}/${track.expected}`;

		// When all spec tests were rejected in default mode (not a wrong-result failure),
		// surface rich declared statuses (flag, plugin, in-progress, not-planned) if declared.
		const useDeclaredBadge =
			nonePassed &&
			!claimed &&
			decl &&
			(decl.status === 'flag' || decl.status === 'plugin' || decl.status === 'in-progress' || decl.status === 'not-planned' || decl.status === 'na');

		// Background color strictly reflects test pass percentage (0% red -> 100% green).
		// Untested / declared-only cells keep transparent backgrounds.
		const bg = measured ? heatPassRate(track.pass, track.expected) : 'transparent';
		const isPlugin = Boolean((useDeclaredBadge && decl?.status === 'plugin') || (!nonePassed && decl?.status === 'plugin'));
		const reasons = track.detail.split('\n').filter((l) => l && !/ passed, /.test(l)).slice(0, 3);
		const stats: [string, string][] = [...track.configurations.map((c): [string, string] => [c.backend, `${c.pass}/${c.total}`])];
		if (decl) {
			stats.push(['declared', declMeta!.label]);
			if (decl.flag) stats.push(['flag', decl.flag]);
			if (decl.plugin) stats.push(['plugin', decl.plugin]);
			if (decl.tracking) stats.push(['tracking', decl.tracking]);
		}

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
							? decl?.status === 'plugin'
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
			isPlugin,
			open: () => (ui.drawer = { type: 'support', fam: f.id, c: e.id, channel: track === rel ? 'stable' : 'development', peers: engines.map((x) => x.id) }),
			tip: tipCard({
				kicker: 'Feature testing · latest',
				title: f.name,
				who: { rt: e.rt, be: e.be, col: e.col, hollow: e.hollow, pattern: e.pattern, ver: shortVer(track.version) },
				value: useDeclaredBadge ? `${declMeta!.label} · ${ratioText} default` : `${ratioText} (${pct}%)`,
				heat: bg === 'transparent' ? '' : bg,
				sub: best ? `${best.failed} failed · ${best.skipped} unsupported${best.missing ? ` · ${best.missing} not run` : ''}` : '',
				stats,
				points: reasons,
				note: decl?.note || '',
				action: 'spec test cases & details'
			})
		};
	}

	const compatGroups = $derived(
		[...new Set(FEATURE_ROWS.map((f) => f.g))].map((g) => {
			const rows = FEATURE_ROWS.filter((f) => f.g === g).map((f) => {
				const contracts = featureContracts(f.id).length;
				return {
					f,
					contracts,
					cells: engines.map((e) => compatView(f, e, contracts))
				};
			});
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
							kicker: 'Fully passed feature families',
							title: g,
							who: { rt: e.rt, be: e.be, col: e.col, hollow: e.hollow, pattern: e.pattern, ver: e.release },
							value: `${full} of ${measuredRows.length}`,
							note: 'Feature families in this group where every spec test passed.'
						})
					};
				})
			};
		})
	);
</script>

<svelte:head>
	<title>Features · wasm.fyi</title>
</svelte:head>

<div class="head">
	<h1>Features</h1>
	<span class="s12 fg3 lim">Latest-runtime spec conformance tests and declared support from <code>engines/*/features.json</code>, cross-referenced with webassembly.org/features.</span>
</div>

<FeatureLeaders cols={engines.map((e) => e.id)} />

<div class="phase-note">
	<span class="sym-ok">✓</span> supported · <code>~</code> partial · <code>✕</code> unsupported / failed · <span class="sym-ok">⚑</span> flag · <span class="plug-inline"><PlugIcon size={11} /></span> plugin · <code>◌</code> in progress · <code>·</code> not planned — cell background reflects test pass rate (0% red → 100% green); expand a feature or hover a cell for individual test results.
</div>

<div class="tbl-wrap scroll">
	<table class="mx wl-table compat">
		<thead>
			<tr>
				<th class="stick th-label feat-h">Feature</th>
				{#each engines as e (e.id)}
					<th class="colh">
						<button class="sort" onclick={() => ui.openProfile(e.rt, e.id)} data-tip={`Open the ${e.rt} profile\nlatest ${e.release || e.main || 'declared only'}`}>
							<span class="rtn"><Swatch marker={e} />{e.rt}</span>
							<span class="mono micro fg3 ver">{e.be || '—'}</span>
						</button>
					</th>
				{/each}
				{#if !apiView.ready}{#each { length: 8 } as _, k (k)}<th class="colh" aria-hidden="true"><span class="skel" style:width="{46 + ((k * 13) % 22)}px"></span></th>{/each}{/if}
			</tr>
		</thead>
		<tbody>
			{#each compatGroups as g (g.g)}
				<tr class="sec">
					<td class="stick grp">
						<button class="grp-btn" aria-expanded={g.open} onclick={() => (ui.collapsed = { ...ui.collapsed, ['feat:' + g.g]: g.open })}>
							<span class="mono caret">{g.open ? '▾' : '▸'}</span><span class="w6">{g.g}</span>
						</button>
					</td>
					{#each g.cells as cell, k (k)}
						<td class="mono small fg2 c gcell" data-tip-card={cell.tip}>{cell.text}</td>
					{/each}
					{#if !apiView.ready}{#each { length: 8 } as _, k (k)}<td class="gcell"></td>{/each}{/if}
				</tr>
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
								<td class="p0 mcell" style:background={x.bg}>
									{#if x.href}
										<a class="cellbtn wcell" href={x.href} style:color={x.color} data-tip-card={x.tip}>
											<span class="sym nowrap plug-val"><PlugIcon size={13} /></span>
										</a>
									{:else if x.open}
										<button class="cellbtn wcell" style:color={x.color} onclick={x.open} data-tip-card={x.tip}>
											<span class="sym nowrap plug-val">{#if x.isPlugin}<PlugIcon size={13} />{/if}{#if x.text}{x.text}{/if}</span>
										</button>
									{:else}
										<div class="wcell" style:color={x.color} data-tip-card={x.tip}>
											<span class="sym nowrap plug-val">{#if x.isPlugin}<PlugIcon size={13} />{/if}{#if x.text}{x.text}{/if}</span>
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
		</tbody>
	</table>
</div>

<div class="feat-legend small" aria-label="Feature support legend">
	<span><strong class="fg">✓</strong> supported</span>
	<span><strong class="fg">~</strong> partial</span>
	<span><strong class="fg2">✕</strong> unsupported / failed</span>
	<span><strong class="fg">⚑</strong> flag</span>
	<span class="plug-inline"><PlugIcon size={11} /> plugin</span>
	<span><strong class="fg3">◌</strong> in progress</span>
	<span><strong class="fg3">·</strong> not planned</span>
	<span><strong class="fg3">–</strong> not tested</span>
</div>

<div class="note">
	Fast single-shot spec conformance tests with exact oracles and trap assertions, not full official WebAssembly spec test-suite certification. Engine maintainers can declare <code>default</code>, <code>flag</code>, <code>plugin</code>, <code>partial</code>, <code>in-progress</code>, <code>unsupported</code>, or <code>not-planned</code> support in <code>engines/&lt;engine&gt;/features.json</code>. See <a href="/api/v1/features.json">/api/v1/features.json</a>.
</div>

<style>
	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 6px 16px;
	}
	h1 {
		font-size: 18px;
		font-weight: 600;
	}
	.s12 {
		font-size: 12px;
	}
	.lim {
		max-width: 820px;
	}
	.phase-note {
		font-size: 12px;
		color: var(--fg2);
		border-left: 2px solid var(--line2);
		padding-left: 10px;
	}
	.w6 {
		font-weight: 600;
	}
	.colh {
		padding: 6px 8px;
		text-align: center;
		border-left: 1px solid var(--line);
	}
	.sort {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 1px;
		margin: 0 auto;
	}
	.rtn {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 12px;
	}
	.ver {
		max-width: 100px;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	td.stick.grp {
		background: var(--bg3);
		padding: 5px 12px;
	}
	.grp-btn {
		display: flex;
		gap: 8px;
		align-items: baseline;
		text-align: left;
	}
	.corpus-toggle {
		font-size: 12px;
		width: 14px;
		flex-shrink: 0;
		color: var(--fg2);
	}
	.caret {
		width: 10px;
	}
	.gcell {
		padding: 5px 8px;
		background: var(--bg3);
		text-align: center;
		border-left: 1px solid var(--line);
	}
	.mcell {
		border-left: 1px solid var(--line);
	}
	.item {
		padding: 6px 12px;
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
	.scroll {
		max-height: calc(68vh / var(--zoom, 1));
	}
	.wl-table {
		min-width: 980px;
	}
	.feat-h {
		min-width: 240px;
	}
	@media (max-width: 720px) {
		.wl-table {
			min-width: 760px;
		}
		.item,
		td.stick.grp {
			padding: 5px 10px;
		}
		.colh {
			padding: 6px 6px;
		}
		.wcell {
			padding: 4px 6px;
			min-height: 30px;
		}
		.grp-btn {
			display: grid;
			grid-template-columns: 10px minmax(0, 1fr);
			column-gap: 6px;
			text-align: left;
		}
		.gcell {
			padding: 4px 6px;
		}
		.item {
			padding-top: 5px;
			padding-bottom: 5px;
			line-height: 1.3;
		}
	}
	.skel-cell {
		padding: 5px 10px;
		text-align: center;
	}
</style>
