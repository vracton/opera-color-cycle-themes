import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const catalog = JSON.parse(readFileSync(new URL("../theme/catalog.json", import.meta.url)));
const manifest = JSON.parse(readFileSync(new URL("../theme/manifest.json", import.meta.url)));
const wallpapers = manifest.mod.payload.wallpaper;
assert.equal(catalog.length, 12);
assert.equal(catalog.reduce((count, group) => count + group.variants.length, 0), 22);
assert.deepEqual(wallpapers.map(w => w.title), catalog.map(group => group.title));
for (let index = 0; index < catalog.length; index++) {
    assert.equal(wallpapers[index].dark.groups[0].layers[0].resource, `scenes/${catalog[index].slug}/index.html`);
}
console.log("All 12 wallpapers passed.");
