"""Compare the native WGSL renderer against the demo's palette algorithm.

Run with Python Playwright and a Chromium browser installed.
"""
import base64
import math
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from import_scenes import SCENES, SIZE, THEME, fetch_scene, palette_keys, palette_interval

CASES = [
    (0, 0), (25001, 413), (27000, 1234), (43200, 17205), (64001, 56000),
    (86399, 1234567), (43200, 80), (25001, 31000), (27000, 53200),
]


def fade(a, b, elapsed, duration):
    if not duration:
        return a
    return tuple(math.floor(x + (y - x) * elapsed / duration) for x, y in zip(a, b))


def demo_colors(scene, second, millis):
    before, after = palette_interval(palette_keys(scene), second)
    elapsed = (second - before[0]) % 86400
    duration = (after[0] - before[0]) % 86400
    a = scene["palettes"][before[1]]["colors"]
    b = scene["palettes"][after[1]]["colors"]
    colors = [fade(c, d, elapsed, duration) for c, d in zip(a, b)]
    for cycle in scene["base"]["cycles"]:
        if not cycle["rate"]:
            continue
        low, high = cycle["low"], cycle["high"]
        size = high - low + 1
        rate = cycle["rate"] / 280
        amount = (math.floor(millis / (1000 / rate) * 100) % (size * 100)) / 100
        shift = math.floor(amount)
        weight = math.floor((amount - shift) * 100)
        active = colors[low:high + 1]
        if cycle["reverse"] == 2:
            active.reverse()
        active = [active[(i - shift) % size] for i in range(size)]
        active = [fade(active[i], active[(i - 1) % size], weight, 100) for i in range(size)]
        if cycle["reverse"] == 2:
            active.reverse()
        colors[low:high + 1] = active
    return colors


GPU_RENDER = """
async ({vertex, fragment, images, cases, width, height}) => {
    const adapter = await navigator.gpu.requestAdapter();
    if (!adapter) throw Error("No WebGPU adapter");
    const device = await adapter.requestDevice();
    const uniform = device.createBuffer({size:64,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST});
    const clock = device.createBuffer({size:32,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST});
    const buffer = device.createBuffer({size:width*height*4,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
    const target = device.createTexture({size:[width,height],format:"rgba8unorm",usage:GPUTextureUsage.RENDER_ATTACHMENT|GPUTextureUsage.COPY_SRC});
    const modules = [vertex,fragment].map(code=>device.createShaderModule({code}));
    for (const module of modules) {
        const errors = (await module.getCompilationInfo()).messages.filter(m=>m.type==="error");
        if (errors.length) throw Error(errors.map(m=>m.message).join("\\n"));
    }
    const uniformLayout = device.createBindGroupLayout({entries:[{binding:0,visibility:GPUShaderStage.FRAGMENT,buffer:{type:"uniform"}}]});
    const textureLayout = device.createBindGroupLayout({entries:[
        {binding:1,visibility:GPUShaderStage.FRAGMENT,texture:{sampleType:"float"}},
        {binding:2,visibility:GPUShaderStage.FRAGMENT,sampler:{}}
    ]});
    const sampler = device.createSampler({minFilter:"linear",magFilter:"linear"});
    const uniforms = [uniform,clock].map(buffer=>device.createBindGroup({layout:uniformLayout,entries:[{binding:0,resource:{buffer}}]}));
    const textureGroups = [];
    for (const encoded of images) {
        const data = Uint8Array.from(atob(encoded), c=>c.charCodeAt(0));
        const image = await createImageBitmap(new Blob([data],{type:"image/png"}));
        const texture = device.createTexture({size:[image.width,image.height],format:"rgba8unorm",usage:GPUTextureUsage.TEXTURE_BINDING|GPUTextureUsage.COPY_DST|GPUTextureUsage.RENDER_ATTACHMENT});
        device.queue.copyExternalImageToTexture({source:image},{texture},[image.width,image.height]);
        textureGroups.push(device.createBindGroup({layout:textureLayout,entries:[
            {binding:1,resource:texture.createView()},{binding:2,resource:sampler}
        ]}));
    }
    const pipeline = await device.createRenderPipelineAsync({
        layout:device.createPipelineLayout({bindGroupLayouts:[uniformLayout,textureLayout,textureLayout,uniformLayout]}),
        vertex:{module:modules[0],entryPoint:"main",buffers:[{arrayStride:8,attributes:[{shaderLocation:0,offset:0,format:"float32x2"}]}]},
        fragment:{module:modules[1],entryPoint:"main",targets:[{format:"rgba8unorm"}]},
        primitive:{topology:"triangle-list"}
    });
    const vertices = new Float32Array([-1,1,-1,-1,1,1,1,1,-1,-1,1,-1]);
    const vertexBuffer = device.createBuffer({size:vertices.byteLength,usage:GPUBufferUsage.VERTEX|GPUBufferUsage.COPY_DST});
    device.queue.writeBuffer(vertexBuffer,0,vertices);
    const results=[];
    for (const [seconds,millis] of cases) {
        const fields=new Float32Array(16);
        fields[8]=millis/1000;
        fields[12]=width;
        fields[13]=height;
        device.queue.writeBuffer(uniform,0,fields);
        device.queue.writeBuffer(clock,0,new Float32Array([2026,11,21,seconds,1]));
        const command=device.createCommandEncoder();
        const pass=command.beginRenderPass({colorAttachments:[{view:target.createView(),loadOp:"clear",storeOp:"store",clearValue:{r:0,g:0,b:0,a:1}}]});
        pass.setPipeline(pipeline);
        pass.setVertexBuffer(0,vertexBuffer);
        [uniforms[0],...textureGroups,uniforms[1]].forEach((g,i)=>pass.setBindGroup(i,g));
        pass.draw(6);
        pass.end();
        command.copyTextureToBuffer({texture:target},{buffer,bytesPerRow:width*4},[width,height]);
        device.queue.submit([command.finish()]);
        await buffer.mapAsync(GPUMapMode.READ);
        const bytes=new Uint8Array(buffer.getMappedRange());
        let binary="";
        for(let i=0;i<bytes.length;i+=16384)binary+=String.fromCharCode(...bytes.subarray(i,i+16384));
        results.push(btoa(binary));
        buffer.unmap();
    }
    device.destroy();
    return results;
}
"""


def expected_frame(scene, case):
    palette = demo_colors(scene, *case)
    reference = [bytes((*color, 255)) for color in palette]
    return b"".join(reference[i] for i in scene["base"]["pixels"])


def main():
    vertex = (THEME / "shaders/vertex.wgsl").read_text()
    fragment = (THEME / "shaders/fragment.wgsl").read_text()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--enable-unsafe-webgpu", "--use-angle=swiftshader"])
        try:
            page = browser.new_page()
            page.goto((THEME / "manifest.json").as_uri())
            for slug, filename in SCENES.items():
                scene = fetch_scene(filename)
                pixels = scene["base"]["pixels"]
                folder = THEME / "scenes" / slug
                images = [base64.b64encode((folder / name).read_bytes()).decode() for name in ("indices.png", "palette.png")]
                actual = page.evaluate(GPU_RENDER, dict(vertex=vertex, fragment=fragment, images=images,
                    cases=CASES, width=SIZE[0], height=SIZE[1]))
                for case, result in zip(CASES, actual):
                    expected = expected_frame(scene, case)
                    rendered = base64.b64decode(result)
                    if rendered != expected:
                        differences = [(i, pixels[i], tuple(expected[i*4:i*4+4]), tuple(rendered[i*4:i*4+4]))
                            for i in range(len(pixels)) if expected[i*4:i*4+4] != rendered[i*4:i*4+4]]
                        raise AssertionError(f"{slug} {case}: {len(differences)} mismatched pixels, examples {differences[:5]}")
                    print(f"{slug} {case}: exact match ({len(pixels):,} pixels)")
                case = (43200, 1234)
                actual = page.evaluate(GPU_RENDER, dict(vertex=vertex, fragment=fragment, images=images,
                    cases=[case], width=1280, height=720))
                native = Image.frombytes("RGBA", SIZE, expected_frame(scene, case))
                cropped = native.resize((1280, 960), Image.Resampling.NEAREST).crop((0, 120, 1280, 840))
                assert base64.b64decode(actual[0]) == cropped.tobytes(), f"{slug}: integer crop mismatch"
                print(f"{slug} 1280x720: exact 2x scale and center crop")
        finally:
            browser.close()


if __name__ == "__main__":
    main()

