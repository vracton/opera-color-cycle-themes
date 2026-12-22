// Opera's native shader uniforms and texture bindings.
struct FragmentUniforms {
    mainColor: vec4<f32>,
    secColor: vec4<f32>,
    time: f32,
    picker: vec2<f32>,
    resolution: vec2<f32>,
    flags: u32,
};

struct DateTimeUniforms {
    year: f32,
    month: f32,
    day: f32,
    seconds: f32,
    is24Hour: f32,
};

@group(0) @binding(0) var<uniform> uniforms: FragmentUniforms;
@group(1) @binding(1) var indices: texture_2d<f32>;
@group(2) @binding(1) var atlas: texture_2d<f32>;
@group(3) @binding(0) var<uniform> clock: DateTimeUniforms;

const RATES = array<i32, 10>(0, 4914, 3762, -4914, 3147, 1995, -1842, 1842, 1074, 1689);
// Offsets into the packed binary64 rounding table, in RGB texels.
const ROUNDING_STEPS = array<u32, 10>(1u, 200u, 1400u, 200u, 2800u, 80u, 1400u, 1400u, 1400u, 2800u);
const ROUNDING_OFFSETS = array<u32, 10>(0u, 0u, 18000u, 0u, 20572u, 21858u, 66858u, 66858u, 69430u, 72002u);
const ROUNDING_ROW: u32 = 290u;
const ROUNDING_LIMIT_MS: u32 = 86400000u;
const DAY: u32 = 86400u;
const SLOT_SECONDS: u32 = 300u;
const TIMELINE_ROW: i32 = 288;
const BLEND_ROW: i32 = 289;

fn bytes(texel: vec4<f32>) -> vec3<u32> {
    return vec3<u32>(round(texel.rgb * 255.0));
}

fn atlas_rgb(index: u32, row: u32) -> vec3<u32> {
    return bytes(textureLoad(atlas, vec2<i32>(i32(index), i32(row)), 0));
}

fn time_of_day_color(index: u32, before: u32, after: u32, elapsed: u32, duration: u32) -> vec3<u32> {
    let a = atlas_rgb(index, before);
    if (elapsed == 0u || duration == 0u) {
        return a;
    }
    let b = atlas_rgb(index, after);
    // Integer weighted interpolation reproduces floor(a + (b-a)*elapsed/duration)
    // without losing precision or introducing a hue-space conversion.
    return (a * (duration - elapsed) + b * elapsed) / duration;
}

fn cycle_phase(millis: u32, rate: u32, size: u32, rateCode: u32) -> u32 {
    // Original cycle speed: rate / 280 palette positions per second.
    // Compute in hundredths, splitting the time to avoid overflow on long sessions.
    let period = size * 100u;
    let whole = (millis / 2800u) * (rate % period);
    let numerator = (millis % 2800u) * rate;
    let fraction = numerator / 2800u;
    var phase = (whole + fraction) % period;
    // Preserve the demo's double-precision rounding at exact phase boundaries.
    // This path is skipped for ordinary animation ticks.
    if (numerator % 2800u == 0u && millis < ROUNDING_LIMIT_MS) {
        let tick = millis / ROUNDING_STEPS[rateCode];
        let address = ROUNDING_OFFSETS[rateCode] + tick / 24u;
        let data = atlas_rgb(address % 1024u, ROUNDING_ROW + address / 1024u);
        let mask = data.r | (data.g << 8u) | (data.b << 16u);
        if ((mask & (1u << (tick % 24u))) != 0u) {
            phase = (phase + period - 1u) % period;
        }
    }
    return phase;
}

@fragment
fn main(@builtin(position) position: vec4<f32>) -> @location(0) vec4<f32> {
    let sourceSize = vec2<f32>(textureDimensions(indices));
    let viewport = uniforms.resolution;
    let scale = max(1.0, ceil(max(viewport.x / sourceSize.x, viewport.y / sourceSize.y)));
    let origin = floor((viewport - sourceSize * scale) * 0.5);
    let pixel = vec2<i32>(floor((position.xy - origin) / scale));
    let pixelData = bytes(textureLoad(indices, pixel, 0));

    let seconds = u32(floor(clock.seconds)) % DAY;
    let timeline = bytes(textureLoad(atlas, vec2<i32>(i32(seconds / SLOT_SECONDS), TIMELINE_ROW), 0));
    let packed = timeline.r | (timeline.g << 8u) | (timeline.b << 16u);
    let before = packed & 511u;
    let after = packed >> 9u;
    let duration = (after * SLOT_SECONDS + DAY - before * SLOT_SECONDS) % DAY;
    let elapsed = (seconds + DAY - before * SLOT_SECONDS) % DAY;

    let index = pixelData.r;
    let size = pixelData.b & 15u;
    if (size == 0u) {
        let color = time_of_day_color(index, before, after, elapsed, duration);
        return vec4<f32>(vec3<f32>(color) / 255.0, 1.0);
    }

    // Active ranges are disjoint for both MVP scenes. Each pixel carries its
    // range metadata, so no per-pixel search over the cycle list is necessary.
    let low = pixelData.g;
    let rateCode = pixelData.b >> 4u;
    let rate = RATES[rateCode];
    let millis = u32(round(uniforms.time * 1000.0));
    let phase = cycle_phase(millis, u32(abs(rate)), size, rateCode);
    let shift = phase / 100u;
    let relative = index - low;
    let backwards = rate < 0;
    let first = select((relative + size - shift) % size, (relative + shift) % size, backwards);
    let second = select((first + size - 1u) % size, (first + 1u) % size, backwards);
    let a = time_of_day_color(low + first, before, after, elapsed, duration);
    if (phase % 100u == 0u) {
        return vec4<f32>(vec3<f32>(a) / 255.0, 1.0);
    }
    let frame = bytes(textureLoad(atlas, vec2<i32>(i32(phase), BLEND_ROW), 0)).r;
    let b = time_of_day_color(low + second, before, after, elapsed, duration);
    let color = (a * (100u - frame) + b * frame) / 100u;
    return vec4<f32>(vec3<f32>(color) / 255.0, 1.0);
}
