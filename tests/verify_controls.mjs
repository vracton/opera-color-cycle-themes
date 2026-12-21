import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { weatherPosition, variantIndex } from "../theme/weather.js";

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


// Values captured directly from Opera's native Color slider in the live iframe.
for (const [color, position] of [
    ["rgb(18, 27, 33)", 0],
    ["rgb(29, 43, 52)", 0.30],
    ["rgb(30, 45, 54)", 0.33],
    ["rgb(32, 46, 56)", 0.36],
    ["rgb(36, 53, 64)", 0.48],
    ["rgb(37, 54, 66)", 0.51],
    ["rgb(43, 62, 76)", 0.66],
    ["rgb(44, 64, 78)", 0.69],
    ["rgb(55, 80, 97)", 0.99],
]) {
    assert.ok(Math.abs(weatherPosition(color) - position) < 1e-9, color);
    for (const count of [1, 2, 3]) {
        assert.equal(variantIndex(weatherPosition(color), count), Math.floor(position * count));
    }
}
for (const [count, x, expected] of [
    [1, 0, 0], [1, 1, 0], [2, 0.4999, 0], [2, 0.5, 1], [2, 1, 1],
    [3, 0.3333, 0], [3, 0.3334, 1], [3, 0.6666, 1], [3, 0.6667, 2], [3, 1, 2],
]) assert.equal(variantIndex(x, count), expected, `${count} variants, x=${x}`);
assert.equal(weatherPosition("invalid"), 0);
assert.equal(manifest.mod.vibe.saturation_settable, true);
assert.deepEqual(manifest.mod.vibe.saturation_range.dark, { h: 0, s: 0, l: 20 });
assert.equal(manifest.mod.vibe["color-sets"].dark[0].background.l, 10);
console.log("Native color slider decoding and equal weather intervals passed.");
