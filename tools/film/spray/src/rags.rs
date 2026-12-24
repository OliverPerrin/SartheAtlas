//! Holes and rags in a cloud, smaller than its air can hold: noise that stands still in the world.
//! Worked out here once for a frame, and not by the renderer at every step of every ray.

fn corner(x: i32, y: i32, z: i32, d: [f32; 3]) -> f32 {
    let mut h = (x as u32).wrapping_mul(0x9E37_79B1) ^ (y as u32).wrapping_mul(0x85EB_CA77) ^ (z as u32).wrapping_mul(0xC2B2_AE3D);
    h ^= h >> 15;
    h = h.wrapping_mul(0x2C1B_3C6D);
    h ^= h >> 13;
    // One of the twelve ways from a cube's middle to its edges.
    let (u, v) = match h % 12 {
        0 => (d[0], d[1]),
        1 => (-d[0], d[1]),
        2 => (d[0], -d[1]),
        3 => (-d[0], -d[1]),
        4 => (d[0], d[2]),
        5 => (-d[0], d[2]),
        6 => (d[0], -d[2]),
        7 => (-d[0], -d[2]),
        8 => (d[1], d[2]),
        9 => (-d[1], d[2]),
        10 => (d[1], -d[2]),
        _ => (-d[1], -d[2]),
    };
    u + v
}

/// Smooth noise about nought, about one metre from hill to hill.
fn noise(p: [f32; 3]) -> f32 {
    let i = p.map(|q| q.floor() as i32);
    let f: [f32; 3] = std::array::from_fn(|q| p[q] - i[q] as f32);
    let s = f.map(|t| t * t * t * (t * (t * 6.0 - 15.0) + 10.0));
    let at = |a: i32, b: i32, c: i32| corner(i[0] + a, i[1] + b, i[2] + c, [f[0] - a as f32, f[1] - b as f32, f[2] - c as f32]);
    let mix = |a: f32, b: f32, t: f32| a + (b - a) * t;
    let low = mix(mix(at(0, 0, 0), at(1, 0, 0), s[0]), mix(at(0, 1, 0), at(1, 1, 0), s[0]), s[1]);
    let high = mix(mix(at(0, 0, 1), at(1, 0, 1), s[0]), mix(at(0, 1, 1), at(1, 1, 1), s[0]), s[1]);
    mix(low, high, s[2])
}

/// What is left of the water at a place in the world, one on the whole. `cell` is as fine as it can be held.
pub fn rag(p: [f32; 3], torn: f32, cell: f32) -> f32 {
    let mut q = [p[0] * 0.75, p[1] * 0.75, p[2] * 0.6];
    let (mut sum, mut part, mut all, mut long) = (0.0, 1.0, 0.0, 1.33);
    while long > 2.2 * cell {
        sum += noise(q) * part;
        all += part;
        part *= 0.62;
        long *= 0.5;
        q = q.map(|v| v * 2.0 + 17.3);
    }
    let n = sum / all.max(1e-6) * 0.5 + 0.5;
    let ramp = if n < 0.52 { ((n - 0.30) / 0.22).max(0.0) * 0.55 } else { (0.55 + (n - 0.52) / 0.20 * 0.45).min(1.0) };
    (ramp * 1.7 * torn + 1.0 - 0.85 * torn).max(0.05)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rags_neither_add_nor_take_water() {
        let (mut sum, mut least, mut most) = (0.0, f32::MAX, 0.0f32);
        for i in 0..60_000 {
            let r = rag([i as f32 * 0.371, (i % 251) as f32 * 0.93, (i % 17) as f32 * 0.41], 0.75, 0.1);
            sum += r;
            least = least.min(r);
            most = most.max(r);
        }
        let mean = sum / 60_000.0;
        assert!((0.88..1.12).contains(&mean), "{mean}");
        assert!(least < 0.6 && most > 1.4, "{least} {most}");
    }
}
