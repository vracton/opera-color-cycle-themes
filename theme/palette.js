const DAY_SECONDS = 86400;
const COLORS = 256;

/** Builds the original 256-color palette in RGBA byte order, once per frame. */
export class PaletteAnimator {
    constructor(scene) {
        this.timeline = scene.timeline;
        this.palettes = scene.palettes;
        this.cycles = scene.cycles;
        this.base = new Uint8Array(COLORS * 4);
        this.colors = new Uint8Array(COLORS * 4);
        this.lastSecond = -1;
        for (let offset = 3; offset < this.base.length; offset += 4) {
            this.base[offset] = 255;
        }
    }

    updateLighting(second) {
        const keys = this.timeline;
        let next = keys.findIndex(([time]) => time > second);
        if (next === -1) next = 0;
        const [beforeTime, beforeName] = keys[(next + keys.length - 1) % keys.length];
        const [afterTime, afterName] = keys[next];
        const elapsed = (second - beforeTime + DAY_SECONDS) % DAY_SECONDS;
        const duration = (afterTime - beforeTime + DAY_SECONDS) % DAY_SECONDS;
        const before = this.palettes[beforeName];
        const after = this.palettes[afterName];

        for (let index = 0; index < COLORS; index++) {
            for (let channel = 0; channel < 3; channel++) {
                const source = index * 3 + channel;
                this.base[index * 4 + channel] = duration === 0
                    ? before[source]
                    : Math.floor(before[source] + (after[source] - before[source]) * elapsed / duration);
            }
        }
        this.lastSecond = second;
    }

    frame(second, millis) {
        if (second !== this.lastSecond) this.updateLighting(second);
        this.colors.set(this.base);

        // The importer verifies that the MVP scenes have disjoint forward and
        // reversed cycling ranges. Work directly from the uncycled palette.
        for (const { low, high, rate, reverse } of this.cycles) {
            const size = high - low + 1;
            const amount = (Math.floor(millis / (1000 / (rate / 280)) * 100) % (size * 100)) / 100;
            const shift = Math.floor(amount);
            const weight = Math.floor((amount - shift) * 100);
            const direction = reverse === 2 ? 1 : -1;

            for (let index = low; index <= high; index++) {
                const first = (index - low + size + direction * shift) % size;
                const second = (first + size + direction) % size;
                const a = (low + first) * 4;
                const b = (low + second) * 4;
                for (let channel = 0; channel < 3; channel++) {
                    const color = this.base[a + channel];
                    this.colors[index * 4 + channel] = Math.floor(color + (this.base[b + channel] - color) * weight / 100);
                }
            }
        }
        return this.colors;
    }
}
