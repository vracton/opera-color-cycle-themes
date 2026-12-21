struct Geometry {
    scale: i32,
    originX: i32,
    originY: i32,
    padding: i32,
    outputSize: vec2<i32>,
};

@group(0) @binding(0) var indices: texture_2d<u32>;
@group(0) @binding(1) var palette: texture_2d<f32>;
@group(0) @binding(2) var<uniform> geometry: Geometry;

const BAYER4 = array<u32, 16>(
    0, 8, 2, 10,
    12, 4, 14, 6,
    3, 11, 1, 9,
    15, 7, 13, 5,
);

// Sample the vignette at the center of an original artwork pixel so its
// ordered dither stays aligned with integer scaling, including during panning.
fn vignetteShade(pixel: vec2<i32>, origin: vec2<i32>) -> f32 {
    let center = vec2<f32>(origin) + (vec2<f32>(pixel) + 0.5) * f32(geometry.scale);
    let v = clamp(center.y / f32(geometry.outputSize.y), 0.0, 1.0);
    // The longest fade is at the corners. Most of the image needs no shading.
    if (v >= 0.15 * (1.0 + 0.56 * 1.85)) {
        return 1.0;
    }

    let u = clamp(center.x / f32(geometry.outputSize.x), 0.0, 1.0);
    let nearCorner = clamp(1.0 - min(u, 1.0 - u) / 0.30, 0.0, 1.0);
    let depth = 0.15 * (1.0 + 0.56 * 1.85 * nearCorner * nearCorner);
    let field = clamp(1.0 - v / depth, 0.0, 1.0);
    let value = field * field * 6.0;
    let base = u32(value);
    let cell = u32(pixel.y & 3) * 4u + u32(pixel.x & 3);
    let threshold = (f32(BAYER4[cell]) + 0.5) / 16.0;
    let level = base + select(0u, 1u, value - f32(base) > threshold);
    return round(255.0 * (1.0 - 0.47 * f32(level) / 6.0)) / 255.0;
}

@vertex
fn vertex_main(@builtin(vertex_index) index: u32) -> @builtin(position) vec4<f32> {
    let vertices = array<vec2<f32>, 3>(
        vec2<f32>(-1.0, -1.0), vec2<f32>(3.0, -1.0), vec2<f32>(-1.0, 3.0)
    );
    return vec4<f32>(vertices[index], 0.0, 1.0);
}

@fragment
fn fragment_main(@builtin(position) position: vec4<f32>) -> @location(0) vec4<f32> {
    let origin = vec2<i32>(geometry.originX, geometry.originY);
    let pixel = (vec2<i32>(position.xy) - origin) / geometry.scale;
    let index = textureLoad(indices, pixel, 0).r;
    let color = textureLoad(palette, vec2<i32>(i32(index), 0), 0);
    return vec4<f32>(color.rgb * vignetteShade(pixel, origin), color.a);
}
