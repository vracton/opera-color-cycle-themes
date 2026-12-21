import assert from "node:assert/strict";
import { BATTERY_FPS, PLUGGED_IN_FPS, FrameRate, watchPower } from "../theme/frame-rate.js";

for (const refresh of [60, 120, 144]) {
    for (const fps of [BATTERY_FPS, PLUGGED_IN_FPS]) {
        const limiter = new FrameRate(fps);
        let frames = 0;
        for (let i = 0; i < refresh * 10; i++) {
            const tick = i * 1000 / refresh + (i % 2) * 0.12;
            if (limiter.shouldRender(tick)) frames++;
        }
        assert.ok(Math.abs(frames - Math.min(fps, refresh) * 10) <= 1, `${refresh} Hz / ${fps} FPS: ${frames}`);
    }
}

const limiter = new FrameRate();
const battery = new EventTarget();
battery.charging = false;
await watchPower(limiter, Promise.resolve(battery));
assert.equal(limiter.interval, 1000 / 30);
battery.charging = true;
battery.dispatchEvent(new Event("chargingchange"));
assert.equal(limiter.interval, 1000 / 120);
battery.charging = false;
battery.dispatchEvent(new Event("chargingchange"));
assert.equal(limiter.interval, 1000 / 30);
console.log("Frame-rate caps and AC/battery switching passed.");
