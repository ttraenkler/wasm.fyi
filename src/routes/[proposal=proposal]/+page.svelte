<script lang="ts">
	import { siteHref } from '$lib/links';
	import { BROWSERS, FEATS, PROPS } from '$lib/data/features';
	import { RTS } from '$lib/data/runtimes';
	import { declaredFeature } from '$lib/data/adapters';
	import { featureContracts } from '$lib/model';
	import type { SupportCode } from '$lib/data/types';
	import { PROPOSAL_IDS } from '$lib/links';
	import { ui } from '$lib/state.svelte';
	import { browserCell, declaredSupportCell, supportCell, supportOf } from '$lib/support';

	let { data } = $props();

	const P = $derived(PROPS[data.id]);
	const PF = $derived(FEATS.find((f) => f.id === data.id)!);
	const status = $derived([
		{ k: 'Phase', v: PF.phase },
		{ k: 'Standard', v: P.ver },
		{ k: 'Spec repository', v: P.repo },
		{ k: 'Evidence scope', v: 'Fast spec conformance tests + engine feature manifests (testing only)' }
	]);
	const browsers = $derived(BROWSERS.map((b, i) => ({ name: b, ...browserCell(PF.b[i]) })));
	const tools = $derived(P.tools.map(([name, c, flag]) => ({ name, flag, ...supportCell(c) })));
	const tests = $derived(featureContracts(data.id));
	const groups = $derived(
		(
			[
				['y', 'Supported'],
				['f', 'Flag / plugin'],
				['p', 'Partial / in progress'],
				['n', 'Unsupported'],
				['-', 'Not planned'],
				['?', 'Unknown']
			] as [SupportCode, string][]
		)
			.map(([code, label]) => ({
				label,
				glyph: supportCell(code).glyph,
				items: RTS.filter((r) => supportOf(r.id, PF, ui.scope) === code).map((r) => {
					const decl = declaredFeature(r.id, PF.id);
					return { r, decl, meta: decl ? declaredSupportCell(decl) : null };
				})
			}))
			.filter((x) => x.items.length)
	);
</script>

<svelte:head>
	<title>{P.title} · wasm.fyi</title>
</svelte:head>

<div class="stack6">
	<div class="title-line">
		<h1>{P.title}</h1>
		<span class="fg2 s13">{P.long}</span>
	</div>
	<div class="others">
		{#each PROPOSAL_IDS as id (id)}
			<a class="other" class:on={id === data.id} href={siteHref(`/${id}`)} aria-current={id === data.id ? 'page' : undefined}>{PROPS[id].title}</a>
		{/each}
	</div>
</div>

<div class="tiles adoption">
	<div class="col">
		<span class="kicker">Status</span>
		{#each status as k (k.k)}
			<div class="kv"><span class="small fg3">{k.k}</span><span class="mono s12">{k.v}</span></div>
		{/each}
		<div class="hist">
			<span class="small fg3">Standardization history</span>
			{#each P.hist as [y, t] (y + t)}
				<div class="hrow"><span class="mono fg3">{y}</span><span>{t}</span></div>
			{/each}
		</div>
	</div>
	<div class="col">
		<span class="kicker">Browsers</span>
		{#if PF.b.some((v) => v && v !== '?')}
			{#each browsers as b (b.name)}
				<div class="srow"><span>{b.name}</span><span class="mono pill" style:background={b.bg} style:color={b.color}>{b.glyph} {b.text}</span></div>
			{/each}
		{:else}
			<p class="small fg3 nobrowser">{BROWSERS.join(', ')}: browser builds are not measured directly; see webassembly.org/features for browser rollout status.</p>
		{/if}
		<span class="kicker mt">Toolchains</span>
		{#each tools as t (t.name)}
			<div class="trow">
				<span>{t.name} <span class="mono micro fg3">{t.flag}</span></span>
				<span class="mono pill0" style:background={t.bg} style:color={t.color}>{t.glyph} {t.text}</span>
			</div>
		{/each}
	</div>
	<div class="col">
		<span class="kicker">Runtimes</span>
		{#each groups as g (g.label)}
			<div class="grp">
				<span class="small fg3">{g.glyph} {g.label}</span>
				<div class="rts">
					{#each g.items as { r, decl, meta } (r.id)}
						{@const tip = decl ? `${r.name}: ${meta?.label}${decl.flag ? ` (${decl.flag})` : ''}${decl.plugin ? ` (${decl.plugin})` : ''}${decl.note ? `\n${decl.note}` : ''}` : `Open ${r.name} runtime profile`}
						{#if r.cfg}
							<button class="rt" onclick={() => ui.openProfile(r.id)} data-tip={tip}>{r.name}</button>
						{:else}
							<span class="rt" data-tip={tip}>{r.name}</span>
						{/if}
					{/each}
				</div>
			</div>
		{/each}
		<a class="link-quiet" href={siteHref('/features')}>Full feature test matrix →</a>
	</div>
</div>

<div class="spec-section">
	<span class="kicker">Spec test cases</span>
	{#if tests.length}
		<div class="test-list">
			{#each tests as t (t.id)}
				<div class="test-card">
					<div class="test-head">
						<span class="mono s12">{t.id}</span>
						{#if t.kb != null}<span class="mono micro fg3">{Math.round(t.kb * 1024)} B</span>{/if}
					</div>
					{#if t.purpose}<p class="small fg2">{t.purpose}</p>{/if}
					{#if t.tags?.length}
						<div class="tags">
							{#each t.tags as tag (tag)}
								<span class="tag mono micro">{tag}</span>
							{/each}
						</div>
					{/if}
				</div>
			{/each}
		</div>
	{:else}
		<p class="small fg3">Test cases are loaded dynamically from <code>corpora/features/manifest.json</code>. Open the <a href={siteHref('/features')}>Features matrix</a> to inspect live pass/fail results per engine.</p>
	{/if}
</div>

<style>
	.stack6 {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.title-line {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 14px;
		align-items: baseline;
	}
	h1 {
		font-size: 20px;
		font-weight: 600;
	}
	.s13 {
		font-size: 13px;
	}
	.s12 {
		font-size: 12px;
	}
	.others {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
	}
	.other {
		border: 1px solid var(--line2);
		padding: 1px 8px;
		font-size: 12px;
		color: var(--fg2);
		text-decoration: none;
	}
	.other.on {
		border-color: var(--fg2);
		background: var(--bg3);
	}
	.adoption {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 0;
		border: 1px solid var(--line);
		margin-top: 12px;
	}
	.col {
		padding: 14px 16px;
		display: flex;
		flex-direction: column;
		gap: 8px;
		border-right: 1px solid var(--line);
	}
	.col:last-child {
		border-right: none;
	}
	.kv,
	.srow,
	.trow {
		display: flex;
		justify-content: space-between;
		gap: 10px;
		align-items: baseline;
		font-size: 12px;
	}
	.hist {
		display: flex;
		flex-direction: column;
		gap: 4px;
		margin-top: 6px;
		padding-top: 8px;
		border-top: 1px solid var(--line);
	}
	.hrow {
		display: flex;
		gap: 10px;
		font-size: 12px;
	}
	.mt {
		margin-top: 8px;
	}
	.pill,
	.pill0 {
		padding: 1px 6px;
		font-size: 11px;
	}
	.grp {
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.rts {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
	}
	.rt {
		border: 1px solid var(--line2);
		padding: 1px 7px;
		font-size: 12px;
		color: var(--fg);
	}
	.link-quiet {
		margin-top: auto;
		font-size: 12px;
		color: var(--fg2);
		text-decoration: underline;
	}
	.nobrowser {
		margin: 0;
		line-height: 1.5;
	}
	.spec-section {
		margin-top: 20px;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}
	.test-list {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
		gap: 10px;
	}
	.test-card {
		border: 1px solid var(--line);
		padding: 12px 14px;
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.test-head {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
		gap: 8px;
	}
	.test-card p {
		margin: 0;
	}
	.tags {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
	}
	.tag {
		border: 1px solid var(--line);
		padding: 1px 5px;
		color: var(--fg3);
	}
	@media (max-width: 820px) {
		.adoption {
			grid-template-columns: 1fr;
		}
		.col {
			border-right: none;
			border-bottom: 1px solid var(--line);
		}
		.col:last-child {
			border-bottom: none;
		}
	}
</style>
