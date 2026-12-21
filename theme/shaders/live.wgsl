struct Geometry {
    scale: i32,
    originX: i32,
    originY: i32,
    padding: i32,
};

@group(0) @binding(0) var indices: texture_2d<u32>;
@group(0) @binding(1) var palette: texture_2d<f32>;
@group(0) @binding(2) var<uniform> geometry: Geometry;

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
    return textureLoad(palette, vec2<i32>(i32(index), 0), 0);
}
