import { GLORP_FEED, parseGlorpSnapshot, type GlorpSnapshot } from './glorp-results';

export const glorpFeed = $state<{ snapshot?: GlorpSnapshot; status: 'idle' | 'loading' | 'ready' | 'error' }>({
	status: 'idle'
});

export async function loadGlorpFeed() {
	if (glorpFeed.status === 'loading' || glorpFeed.status === 'ready') return;
	glorpFeed.status = 'loading';
	try {
		const response = await fetch(GLORP_FEED);
		if (!response.ok) throw new Error(`Glorp feed returned ${response.status}`);
		glorpFeed.snapshot = parseGlorpSnapshot(await response.json());
		glorpFeed.status = 'ready';
	} catch {
		glorpFeed.status = 'error';
	}
}
