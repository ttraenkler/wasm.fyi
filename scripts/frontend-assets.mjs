import { mkdir, copyFile, cp, writeFile, rm, readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

const basePath = (process.env.BASE_PATH || '').replace(/\/$/, '');
const publicRoot = `https://wasm.fyi${basePath}/`;

const featCatalog = await readFile(resolve('engines/features-catalog.json'), 'utf8')
	.then(JSON.parse)
	.catch(() => null);
const proposalIds = (featCatalog?.groups ?? [])
	.flatMap((g) => g.features ?? [])
	.filter((f) => f.page && f.id)
	.map((f) => f.id);

const output = resolve('.wasmfyi/frontend-assets');
await mkdir(output, { recursive: true });
for (const name of ['favicon.svg']) {
	await copyFile(resolve('static', name), resolve(output, name));
}
await cp(resolve('static/brand'), resolve(output, 'brand'), { recursive: true });
await cp(resolve('static/fonts'), resolve(output, 'fonts'), { recursive: true });
await copyFile(resolve('static/install.sh'), resolve(output, 'install.sh'));
await writeFile(resolve(output, 'robots.txt'), `User-agent: *\nAllow: /\nSitemap: ${publicRoot}sitemap.xml\n`);
// An offline build uses the complete, checked-in metadata snapshots.
const apiOrigin = process.env.WASMFYI_PRERENDER_API_ORIGIN;
if (apiOrigin) {
	const metadata = await Promise.all(['llms.txt', 'llms-full.txt', 'sitemap.xml'].map(async (name) => {
		const url = new URL('/' + name, apiOrigin);
		const response = await fetch(url, { signal: AbortSignal.timeout(15_000) });
		if (!response.ok) throw new Error(`Could not refresh ${name}: HTTP ${response.status}`);
		const mime = name === 'sitemap.xml' ? 'application/xml' : 'text/plain';
		if (!response.headers.get('content-type')?.startsWith(mime)) {
			throw new Error(`Could not refresh ${name}: expected ${mime}`);
		}
		let body = await response.text();
		if (name === 'sitemap.xml' && basePath) {
			body = body.replaceAll('<loc>https://wasm.fyi/', '<loc>' + publicRoot);
		}
		return { name, body };
	}));
	await Promise.all(metadata.map(({ name, body }) => writeFile(resolve(output, name), body)));
}

const marker = resolve(output, 'baked-pages.json');
if (apiOrigin) {
	await writeFile(
		marker,
		JSON.stringify({
			schema: 1,
			routes: ['/', '/benchmarks', '/features', '/health', '/compare', ...proposalIds.map((id) => `/${id}`)],
		}),
	);
} else {
	await rm(marker, { force: true });
}
