import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync} from 'node:fs';
import {samples,categories,events} from '../lib/catalog.ts';
test('every demo stream resolves to unique artist, stream, category and artwork',()=>{
 assert.equal(new Set(samples.map(s=>s.slug)).size,samples.length);
 for(const s of samples){assert.ok(categories.includes(s.category));assert.ok(existsSync('public'+s.image));assert.ok(s.preview);assert.ok(s.stats.viewers>=0)}
});
test('event references resolve to demo artist profiles',()=>{
 for(const e of events)assert.ok(samples.some(s=>s.artist.username===e.artist))
});
