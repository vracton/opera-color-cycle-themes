export const PLUGGED_IN_FPS = 120;
export const BATTERY_FPS = 30;

/** Frame deadlines follow the display clock without dropping every other frame to jitter. */
export class FrameRate {
    constructor(fps = BATTERY_FPS) {
        this.setRate(fps);
    }

    setRate(fps) {
        this.interval = 1000 / fps;
        this.nextFrame = -Infinity;
    }

    shouldRender(now) {
        if (now + 0.5 < this.nextFrame) return false;
        if (now - this.nextFrame > this.interval) this.nextFrame = now;
        this.nextFrame += this.interval;
        return true;
    }
}

export async function watchPower(frameRate, batteryPromise = navigator.getBattery?.()) {
    try {
        const battery = await batteryPromise;
        if (!battery) return;
        const update = () => frameRate.setRate(battery.charging ? PLUGGED_IN_FPS : BATTERY_FPS);
        battery.addEventListener("chargingchange", update);
        update();
    } catch (error) {
        // Continue at the battery-friendly default when power information is unavailable.
        console.warn("Living Worlds: battery status unavailable", error);
    }
}
