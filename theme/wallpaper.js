import { PaletteAnimator } from "./palette.js";
import { createRenderer } from "./renderer.js";
import { FrameRate, watchPower } from "./frame-rate.js";

async function load(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`Could not load ${url}: ${response.status}`);
    return response;
}

async function start() {
    const canvas = document.querySelector("canvas");
    const [scene, pixels, shader, adapter] = await Promise.all([
        load("scene.json").then(response => response.json()),
        load("indices.bin").then(response => response.arrayBuffer()),
        load(new URL("./shaders/live.wgsl", import.meta.url)).then(response => response.text()),
        navigator.gpu?.requestAdapter(),
    ]);
    if (!adapter) throw new Error("WebGPU is unavailable");

    const device = await adapter.requestDevice();
    const format = navigator.gpu.getPreferredCanvasFormat();
    const context = canvas.getContext("webgpu");
    context.configure({ device, format, alphaMode: "opaque" });
    const renderer = await createRenderer(device, format, scene, new Uint8Array(pixels), shader);
    const animator = new PaletteAnimator(scene);
    let initialized = false;
    const startTime = performance.now();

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

    requestAnimationFrame(frame);
}

start().catch(error => console.error("Living Worlds wallpaper:", error));
