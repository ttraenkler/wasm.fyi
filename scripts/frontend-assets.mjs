import { mkdir, copyFile, cp, writeFile, rm } from 'node:fs/promises';
import { resolve } from 'node:path';

const basePath = (process.env.BASE_PATH || '').replace(/\/$/, '');
const publicRoot = `https://wasm.fyi${basePath}/`;

const output = resolve('.wasmfyi/frontend-assets');
await mkdir(output, { recursive: true });
for (const name of ['favicon.svg']) {
	await copyFile(resolve('static', name), resolve(output, name));
}
await cp(resolve('static/brand'), resolve(output, 'brand'), { recursive: true });
await cp(resolve('static/fonts'), resolve(output, 'fonts'), { recursive: true });
await copyFile(resolve('static/install.sh'), resolve(output, 'install.sh'));
await writeFile(resolve(output, 'robots.txt'), `User-agent: *\nAllow: /\nSitemap: ${publicRoot}sitemap.xml\n`);
await writeFile(
	resolve(output, 'llms.txt'),
	`# wasm.fyi\n\nOpen, source-built, reproducible WebAssembly runtime benchmarks (152 standalone pure Wasm 1.0 MVP projects + private scorp holdout) and Wasm 1.0/2.0/3.0 feature support across bare-metal ARM64 (darwin-arm64: Apple M4 Max) and x86-64 (linux-amd64-5950x: AMD Ryzen 9 5950X, linux-amd64: AMD Ryzen 7 7800X3D) hosts.\n\n## Endpoints\n- GET /api/v1/index.json — machines, adapters, corpora, and endpoints\n- GET /api/v1/engines.json — active adapters, backends, versions, and repositories\n- GET /api/v1/features.json — Wasm 1.0/2.0/3.0 feature support matrix and flags\n- GET /api/v1/corpora.json — public pure Wasm 1.0 MVP corpora manifest\n- GET /api/v1/summary/{machine}.json — category-weighted geomean ratios, 95% bootstrap CIs, rank intervals, and W/L/T counts\n- GET /api/v1/raw/{machine}/{engine}.json — raw per-launch timing samples\n- GET /llms-full.txt — expanded Markdown reference with live per-machine leaderboards, active engine inventory, and corpus categories\n`,
);
await copyFile(resolve(output, 'llms.txt'), resolve(output, 'llms-full.txt'));
await writeFile(
	resolve(output, 'sitemap.xml'),
	'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
		['', 'benchmarks/', 'features/', 'simd/', 'gc/', 'memory64/', 'threads/']
			.map((p) => `<url><loc>${publicRoot}${p}</loc></url>`)
			.join('') +
		'</urlset>',
);

const marker = resolve(output, 'baked-pages.json');
if (process.env.WASMFYI_PRERENDER_API_ORIGIN) {
	await writeFile(
		marker,
		JSON.stringify({
			schema: 1,
			routes: ['/', '/benchmarks', '/features', '/health', '/compare', '/simd', '/gc', '/memory64', '/threads'],
		}),
	);
} else {
	await rm(marker, { force: true });
}
