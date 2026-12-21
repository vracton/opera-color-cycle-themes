// The native Color slider changes the dark background lightness from 10% to
// 30% in steps of 3% of the slider's travel (Opera One 142).
const BASE_LIGHTNESS = 0.1;
const LIGHTNESS_RANGE = 0.2;
const SLIDER_STEP = 0.03;

export function weatherPosition(color) {
    const match = /^rgb\(\s*(\d+),\s*(\d+),\s*(\d+)\s*\)$/.exec(color);
    if (!match) return 0;
    const channels = match.slice(1).map(Number);
    const lightness = (Math.min(...channels) + Math.max(...channels)) / 510;
    // Recover the slider tick after Opera quantizes the HSL color to RGB.
    const tick = Math.round((lightness - BASE_LIGHTNESS) / LIGHTNESS_RANGE / SLIDER_STEP);
    return Math.max(0, Math.min(1, tick * SLIDER_STEP));
}

export function variantIndex(position, count) {
    return Math.min(count - 1, Math.floor(position * count));
}

export function readWeatherIndex(count) {
    if (count === 1) return 0;
    const color = getComputedStyle(document.documentElement).color;
    return variantIndex(weatherPosition(color), count);
}
