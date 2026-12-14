use minijinja::{context, Environment};

#[no_mangle]
pub extern "C" fn run() -> i32 {
    let mut env = Environment::new();
    env.add_template("page", r#"
<!doctype html>
<html><head><title>{{ title }}</title></head>
<body>
<h1>{{ title | upper }}</h1>
<ul>
{% for item in items %}
  <li class="{% if loop.index is even %}even{% else %}odd{% endif %}">
    <a href="/bench/{{ item.slug }}">{{ item.name }}</a>: {{ item.ms }} ms
  </li>
{% endfor %}
</ul>
</body></html>
"#).unwrap();
    let tmpl = env.get_template("page").unwrap();
    let items: Vec<_> = (0..40).map(|i| context!(
        slug => format!("bench-{i}"),
        name => format!("Workload #{i} <Wasm 1.0>"),
        ms => (i * 17) % 100 + 1
    )).collect();
    let mut acc: u32 = 2166136261;
    for k in 0..10 {
        let html = tmpl.render(context!(title => format!("wasm.fyi report #{k}"), items => &items)).unwrap();
        acc = (acc ^ (html.len() as u32)).wrapping_mul(16777619);
        for &b in html.as_bytes().iter().step_by(41) {
            acc = (acc ^ (b as u32)).wrapping_mul(16777619);
        }
    }
    (acc & 0x7fffffff) as i32
}
