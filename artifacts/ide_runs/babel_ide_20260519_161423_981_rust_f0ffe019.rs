fn _babel_range(start: i32, end: i32, step: i32) -> Vec<i32> {
    let mut values = Vec::new();
    if step == 0 { return values; }
    let mut value = start;
    if step > 0 {
        while value <= end { values.push(value); value += step; }
    } else {
        while value >= end { values.push(value); value += step; }
    }
    values
}

fn MEM_NEW(size: i32) -> Vec<i32> {
    vec![0; size as usize]
}

fn MEM_GET(buf: &Vec<i32>, idx: i32) -> i32 {
    buf[idx as usize]
}

fn MEM_SET(buf: &mut Vec<i32>, idx: i32, value: i32) -> i32 {
    buf[idx as usize] = value;
    value
}

fn MEM_LEN(buf: &Vec<i32>) -> i32 {
    buf.len() as i32
}

struct Counter {
    value: i32,
}

impl Counter {
    fn new(seed: i32) -> Self {
        let mut self_obj = Self { value: 0 };
        self_obj.value = seed;
        self_obj
    }
    fn inc(&mut self, delta: i32) -> i32 {
        self.value = self.value + delta;
        return self.value;
    }
}

fn main() {
    let mut c = Counter::new(10);
    println!("{}", vec![format!("{}", "Counter="), format!("{}", c.inc(5))].join(""));
}
