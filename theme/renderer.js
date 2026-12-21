/** Full-resolution WebGPU renderer. The palette is just 1 KiB per frame. */
export async function createRenderer(device, format, scene, pixels, shaderCode) {
    const { width, height } = scene;
    const indexTexture = device.createTexture({
        size: [width, height],
        format: "r8uint",
        usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST,
    });
    function setIndices(pixels) {
        device.queue.writeTexture({ texture: indexTexture }, pixels,
            { bytesPerRow: width }, [width, height]);
    }
    setIndices(pixels);

    const paletteTexture = device.createTexture({
        size: [256, 1],
        format: "rgba8unorm",
        usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST,
    });
    const geometry = device.createBuffer({
        size: 16,
        usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST,
    });

    const module = device.createShaderModule({ code: shaderCode });
    const pipeline = await device.createRenderPipelineAsync({
        layout: "auto",
        vertex: { module, entryPoint: "vertex_main" },
        fragment: { module, entryPoint: "fragment_main", targets: [{ format }] },
        primitive: { topology: "triangle-list" },
    });
    const bindings = device.createBindGroup({
        layout: pipeline.getBindGroupLayout(0),
        entries: [
            { binding: 0, resource: indexTexture.createView() },
            { binding: 1, resource: paletteTexture.createView() },
            { binding: 2, resource: { buffer: geometry } },
        ],
    });

    return {
        setIndices,
        resize(outputWidth, outputHeight) {
            const scale = Math.max(1, Math.ceil(Math.max(outputWidth / width, outputHeight / height)));
            const x = Math.floor((outputWidth - width * scale) / 2);
            const y = Math.floor((outputHeight - height * scale) / 2);
            device.queue.writeBuffer(geometry, 0, new Int32Array([scale, x, y, 0]));
        },

        encode(encoder, view, palette) {
            device.queue.writeTexture({ texture: paletteTexture }, palette,
                { bytesPerRow: 1024 }, [256, 1]);
            const pass = encoder.beginRenderPass({
                colorAttachments: [{ view, loadOp: "clear", storeOp: "store", clearValue: [0, 0, 0, 1] }],
            });
            pass.setPipeline(pipeline);
            pass.setBindGroup(0, bindings);
            pass.draw(3);
            pass.end();
        },
    };
}
