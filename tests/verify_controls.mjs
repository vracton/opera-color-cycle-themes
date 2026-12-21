import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";

const catalog = JSON.parse(readFileSync(new URL("../theme/catalog.json", import.meta.url)));
const manifest = JSON.parse(readFileSync(new URL("../theme/manifest.json", import.meta.url)));
const variants = catalog.flatMap(group => group.variants);
const wallpapers = manifest.mod.payload.wallpaper;
assert.equal(catalog.length, 12);
assert.equal(variants.length, 22);
assert.equal(wallpapers.length, variants.length);
assert.equal(new Set(wallpapers.map(wallpaper => wallpaper.id)).size, variants.length);
for (let index = 0; index < variants.length; index++) {
    const slug = variants[index].slug;
    const resource = wallpapers[index].dark.groups[0].layers[0].resource;
    assert.equal(resource, `scenes/${slug}/index.html`);
    assert.ok(existsSync(new URL(`../theme/${resource}`, import.meta.url)));
    assert.equal(wallpapers[index].dark.preview["176x124"], `scenes/${slug}/preview.png`);
}
console.log("All 22 wallpaper variants passed.");
