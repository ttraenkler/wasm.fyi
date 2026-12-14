use serde::Deserialize;
use std::collections::BTreeMap;

const DOC: &str = include_str!("fixture.toml");

#[derive(Deserialize)]
struct Config {
    package: Package,
    dependencies: BTreeMap<String, Dep>,
    service: Vec<Service>,
}
#[derive(Deserialize)]
struct Package { name: String, version: String, edition: String }
#[derive(Deserialize)]
struct Dep { version: String, features: Vec<String> }
#[derive(Deserialize)]
struct Service { name: String, port: u16, replicas: u32, tls: bool }

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut acc: u32 = 2166136261;
    for _ in 0..5 {
        let cfg: Config = toml::from_str(DOC).unwrap();
        acc = (acc ^ (cfg.package.name.len() as u32 + cfg.package.version.len() as u32 + cfg.package.edition.len() as u32)).wrapping_mul(16777619);
        for (k, d) in &cfg.dependencies {
            acc = (acc ^ (k.len() as u32 + d.version.len() as u32 + d.features.len() as u32)).wrapping_mul(16777619);
        }
        for s in &cfg.service {
            let v = (s.port as u32) ^ (s.replicas * 13) ^ (s.name.len() as u32) ^ (s.tls as u32);
            acc = (acc ^ v).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
