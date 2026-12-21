import { PaletteAnimator } from "./palette.js";
import { createRenderer } from "./renderer.js";
import { FrameRate, watchPower } from "./frame-rate.js";
import { readWeatherIndex } from "./weather.js";

async function load(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`Could not load ${url}: ${response.status}`);
    return response;
}

async function start() {
    const canvas = document.querySelector("canvas");
    const catalog = await load(new URL("./catalog.json", import.meta.url)).then(response => response.json());
    const slug = new URL(".", document.baseURI).pathname.split("/").filter(Boolean).at(-1);
    const group = catalog.find(entry => entry.slug === slug);
    if (!group) throw new Error(`Unknown scene group: ${slug}`);
    const assets = new Map();

    function getVariant(index) {
        if (!assets.has(index)) {
            const folder = new URL(`./scenes/${group.variants[index].slug}/`, import.meta.url);
            assets.set(index, Promise.all([
                load(new URL("scene.json", folder)).then(response => response.json()),
                load(new URL("indices.bin", folder)).then(response => response.arrayBuffer()),
            ]).then(([scene, pixels]) => ({ scene, pixels: new Uint8Array(pixels) })).catch(error => {
                assets.delete(index);
                throw error;
            }));
        }
        return assets.get(index);
    }

    let requestedIndex = readWeatherIndex(group.variants.length);
    let activeIndex = requestedIndex;
    const [{ scene, pixels }, shader, adapter] = await Promise.all([
        getVariant(requestedIndex),
        load(new URL("./shaders/live.wgsl", import.meta.url)).then(response => response.text()),
        navigator.gpu?.requestAdapter(),
    ]);
    if (!adapter) throw new Error("WebGPU is unavailable");

    const device = await adapter.requestDevice();
    const format = navigator.gpu.getPreferredCanvasFormat();
    const context = canvas.getContext("webgpu");
    context.configure({ device, format, alphaMode: "opaque" });
    const renderer = await createRenderer(device, format, scene, pixels, shader);
    let animator = new PaletteAnimator(scene);
    let retryWeatherAt = 0;
    let initialized = false;
    const startTime = performance.now();

    async function selectWeather(index) {
        if (index === requestedIndex) return;
        requestedIndex = index;
        if (index === activeIndex) return;
        try {
            const { scene, pixels } = await getVariant(index);
            if (requestedIndex !== index) return;
            renderer.setIndices(pixels);
            animator = new PaletteAnimator(scene);
            activeIndex = index;
            if (initialized) drawFrame(performance.now());
        } catch (error) {
            if (requestedIndex === index) {
                requestedIndex = activeIndex;
                retryWeatherAt = performance.now() + 1000;
            }
            console.error("Living Worlds: could not load weather variant", error);
        }
    }

    function resize(width, height) {
        if (width < 1 || height < 1) return;
        if (canvas.width === width && canvas.height === height && initialized) return;
        canvas.width = width;
        canvas.height = height;
        renderer.resize(width, height);
        initialized = true;
        drawFrame(performance.now());
    }

    function measure() {
        const { width, height } = canvas.getBoundingClientRect();
        resize(Math.round(width * devicePixelRatio), Math.round(height * devicePixelRatio));
    }

    measure();
    const observer = new ResizeObserver(([entry]) => {
        const physical = entry.devicePixelContentBoxSize?.[0];
        if (physical) resize(physical.inlineSize, physical.blockSize);
        else measure();
    });
    observer.observe(canvas, { box: "device-pixel-content-box" });

    const frameRate = new FrameRate();
    watchPower(frameRate);

    function drawFrame(now) {
        const date = new Date();
        const second = date.getHours() * 3600 + date.getMinutes() * 60 + date.getSeconds();
        const palette = animator.frame(second, Math.max(0, Math.floor(now - startTime)));
        const encoder = device.createCommandEncoder();
        renderer.encode(encoder, context.getCurrentTexture().createView(), palette);
        device.queue.submit([encoder.finish()]);
    }

    function frame(now) {
        requestAnimationFrame(frame);
        if (initialized && frameRate.shouldRender(now)) drawFrame(now);
    }

    // The native theme preview suspends animation frames even while visible.
    // Poll the color only in visible multi-variant wallpapers, and render once
    // when the scene changes so the preview can update with animation suspended.
    if (group.variants.length > 1) {
        let weatherTimer = null;

        function pollWeather() {
            if (performance.now() >= retryWeatherAt) {
                selectWeather(readWeatherIndex(group.variants.length));
            }
        }

        function updateWeatherPolling() {
            if (document.visibilityState === "visible") {
                if (weatherTimer === null) {
                    pollWeather();
                    weatherTimer = setInterval(pollWeather, 125);
                }
            } else if (weatherTimer !== null) {
                clearInterval(weatherTimer);
                weatherTimer = null;
            }
        }

        updateWeatherPolling();
        document.addEventListener("visibilitychange", updateWeatherPolling);
    }

    requestAnimationFrame(frame);
}

start().catch(error => console.error("Living Worlds wallpaper:", error));
