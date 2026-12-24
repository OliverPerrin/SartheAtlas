mod bake;
mod grid;
mod lattice;
mod report;
use grid::Grid;
use lattice::Lattice;
use report::{Report, normalize};
use std::{
    fs::File,
    io::{BufWriter, Write},
    time::Instant,
};

fn main() {
    rayon::ThreadPoolBuilder::new().num_threads(4).build_global().unwrap();
    let start = Instant::now();
    let args: Vec<_> = std::env::args().collect();
    assert!(
        args.len() >= 4,
        "expected sphere diameter steps, or mesh spacing steps [field], or mesh spacing report field, or mesh spacing bake field output"
    );
    let h: f32 = args[2].parse().unwrap();
    assert!(if args[1] == "sphere" { (4.0..=28.0).contains(&h) } else { (0.023..=0.04).contains(&h) });
    let g = if args[1] == "sphere" { Grid::sphere(h as usize) } else { Grid::car(&args[1], h) };
    if args[3] == "report" {
        Report::measure(&g, &bake::field(&g, &args[4])).print();
        return;
    }
    if args[3] == "bake" {
        bake::save(&g, &args[1], &args[4], &args[5]);
        return;
    }
    let speed = 0.065;
    let tau = if g.sphere { 0.5 + 3. * speed * h / 100. } else { 0.5 + 0.028 * 0.025 / h };
    let mut solver = Lattice::new(&g, speed, tau, if g.sphere { 0. } else { 0.19 });
    let steps: usize = args[3].parse().unwrap();
    assert!(steps >= 60 && steps.is_multiple_of(60), "use a multiple of 60 for equal averaging windows");
    println!(
        "{} {}x{}x{} cells, {} solid, tau={tau} start={:.2}s",
        args[1],
        g.nx,
        g.ny,
        g.nz,
        g.solid.iter().filter(|s| **s != 0).count(),
        start.elapsed().as_secs_f32()
    );
    let mut avg = vec![[0.; 4]; g.solid.len()];
    let mut first = avg.clone();
    let window = steps / 6 / 10 * 10;
    for step in 1..=steps {
        solver.step();
        if step > steps - 2 * window && step % 10 == 0 {
            solver.accumulate(&mut avg, 10. / window as f32);
            if step == steps - window {
                normalize(&g, &mut avg, speed);
                print!("window A ");
                Report::measure(&g, &avg).print();
                std::mem::swap(&mut first, &mut avg);
            }
        } else if step % 800 == 0 || step == 200 {
            print!("step {step} {:.2}s ", start.elapsed().as_secs_f32());
            avg.fill([0.; 4]);
            solver.accumulate(&mut avg, 1.);
            normalize(&g, &mut avg, speed);
            Report::measure(&g, &avg).print();
            avg.fill([0.; 4]);
        }
    }
    drop(solver);
    normalize(&g, &mut avg, speed);
    print!("window B ");
    Report::measure(&g, &avg).print();
    let mut diff = 0.;
    let mut count = 0;
    for (i, (a, b)) in avg.iter_mut().zip(first).enumerate() {
        let [x, y, z] = g.pos(i);
        if g.solid[i] == 0 && y > 0. && z > 0. && y < 1.6 && z < 1.4 && x.abs() < 3.6 {
            diff += (0..3).map(|k| (a[k] - b[k]).powi(2) as f64).sum::<f64>();
            count += 1;
        }
        for k in 0..4 {
            a[k] = (a[k] + b[k]) * 0.5;
        }
    }
    let rms = (diff / count as f64).sqrt();
    print!("mean {:.2}s rms={rms:.4} ", start.elapsed().as_secs_f32());
    let report = Report::measure(&g, &avg);
    report.print();
    if let Some(path) = args.get(4) {
        let mut f = BufWriter::new(File::create(path).unwrap());
        for a in avg {
            for v in a {
                f.write_all(&v.to_le_bytes()).unwrap();
            }
        }
        f.flush().unwrap();
    }
    assert!(report.imbalance.abs() < 1. && rms < 0.08);
    assert!(if g.sphere { (report.wake - 0.884).abs() < 0.09 } else { report.signs() });
}
