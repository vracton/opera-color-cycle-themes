// Opera's native Color slider exposes 34 ticks, from 0% to 99%.
// The theme palette changes by exactly one RGB channel level in total per
// tick. Its original background color (18, 27, 33) is tick 17, the center.
const FIRST_COLOR_SUM = 61;
const LAST_TICK = 33;
const CENTER_TICK = 17;

export function cropPositionFromColor(color) {
    const match = /^rgb\(\s*(\d+),\s*(\d+),\s*(\d+)\s*\)$/.exec(color);
    if (!match) return 0.5;
    const [r, g, b] = match.slice(1).map(Number);
    if (r < 13 || r > 23 || g < 21 || g > 32 || b < 27 || b > 39) return 0.5;
    const tick = r + g + b - FIRST_COLOR_SUM;
    if (tick < 0 || tick > LAST_TICK) return 0.5;

    // Map the nearest native tick to exactly centered cropping.
    if (tick <= CENTER_TICK) return tick / (2 * CENTER_TICK);
    return 0.5 + (tick - CENTER_TICK) / (2 * (LAST_TICK - CENTER_TICK));
}

export function readCropPosition() {
    return cropPositionFromColor(getComputedStyle(document.documentElement).color);
}

export function cropGeometry(width, height, outputWidth, outputHeight, position = 0.5) {
    const scale = Math.max(1, Math.ceil(Math.max(outputWidth / width, outputHeight / height)));
    const overflowX = width * scale - outputWidth;
    const overflowY = height * scale - outputHeight;

    // Pan vertically for a wider viewport and horizontally for a taller one.
    // This selects the axis losing the larger fraction of the scaled artwork.
    const vertical = outputWidth * height > outputHeight * width;
    const x = -Math.round(overflowX * (vertical ? 0.5 : position));
    const y = -Math.round(overflowY * (vertical ? position : 0.5));
    return new Int32Array([scale, x, y, 0]);
}
