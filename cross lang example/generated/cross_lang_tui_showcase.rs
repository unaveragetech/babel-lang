fn _unilingua_range(start: i32, end: i32, step: i32) -> Vec<i32> {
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

fn print_header() {
    println!("{}", vec![format!("{}", "============================================")].join(""));
    println!("{}", vec![format!("{}", "      UNILINGUA CROSS-LANG TERMINAL SHOWCASE    ")].join(""));
    println!("{}", vec![format!("{}", "============================================")].join(""));
}

fn add(a: i32, b: i32) -> i32 {
    return a + b;
}

fn show_menu(page: i32) {
    println!("{}", vec![format!("{}", "")].join(""));
    println!("{}", vec![format!("{}", "[MAIN MENU]")].join(""));
    if page == 1 {
        println!("{}", vec![format!("{}", "1) Algorithms Panel")].join(""));
        println!("{}", vec![format!("{}", "2) Scores Panel")].join(""));
        println!("{}", vec![format!("{}", "3) Prime Scanner Panel")].join(""));
    }
    else if page == 2 {
        println!("{}", vec![format!("{}", "1) Detail: recursion and loops")].join(""));
        println!("{}", vec![format!("{}", "2) Detail: arrays and aggregation")].join(""));
        println!("{}", vec![format!("{}", "3) Detail: control flow and guards")].join(""));
    }
    else {
        println!("{}", vec![format!("{}", "1) Exit summary")].join(""));
        println!("{}", vec![format!("{}", "2) Output complete")].join(""));
        println!("{}", vec![format!("{}", "3) Thank you for testing Unilingua")].join(""));
    }
}

fn run_algorithms_panel() {
    println!("{}", vec![format!("{}", "")].join(""));
    println!("{}", vec![format!("{}", "[Algorithms Panel]")].join(""));
    let mut x = 84;
    let mut y = 15;
    let mut sum = add(x, y);
    let mut diff = x - y;
    let mut product = x * y;
    let mut rem = x % y;
    println!("{}", vec![format!("{}", "x="), format!("{:?}", x), format!("{}", ", y="), format!("{:?}", y)].join(""));
    println!("{}", vec![format!("{}", "sum="), format!("{:?}", sum), format!("{}", ", diff="), format!("{:?}", diff)].join(""));
    println!("{}", vec![format!("{}", "product="), format!("{:?}", product), format!("{}", ", remainder="), format!("{:?}", rem)].join(""));
}

fn run_scores_panel() {
    println!("{}", vec![format!("{}", "")].join(""));
    println!("{}", vec![format!("{}", "[Scores Panel]")].join(""));
    let mut scores = vec![78, 85, 91];
    scores.push(88);
    scores[0 as usize] = 80;
    let mut count = scores.len() as i32;
    let mut total = 0;
    let mut i = 0;
    while i < count {
        total += scores[i as usize];
        i += 1;
    }
    let mut avg = total / count;
    println!("{}", vec![format!("{}", "scores="), format!("{:?}", scores)].join(""));
    println!("{}", vec![format!("{}", "count="), format!("{:?}", count), format!("{}", ", total="), format!("{:?}", total), format!("{}", ", avg="), format!("{:?}", avg)].join(""));
    if avg >= 90 {
        println!("{}", vec![format!("{}", "classification=HONORS")].join(""));
    }
    else {
        println!("{}", vec![format!("{}", "classification=STANDARD")].join(""));
    }
    println!("{}", vec![format!("{}", "high band entries:")].join(""));
    let mut j = 0;
    while j < count {
        let mut s = scores[j as usize];
        if s < 85 {
            j += 1;
            continue;
        }
        println!("{}", vec![format!("{}", " - "), format!("{:?}", s)].join(""));
        j += 1;
    }
}

fn run_prime_panel(limit: i32) {
    println!("{}", vec![format!("{}", "")].join(""));
    println!("{}", vec![format!("{}", "[Prime Scanner Panel]")].join(""));
    println!("{}", vec![format!("{}", "scan limit="), format!("{:?}", limit)].join(""));
    for p in _unilingua_range(1, limit, 1) {
        if p == 9 {
            continue;
        }
        if p > 19 {
            break;
        }
        if p % 2 != 0 {
            println!("{}", vec![format!("{}", "prime="), format!("{:?}", p)].join(""));
        }
    }
}

fn run_footer() {
    println!("{}", vec![format!("{}", "")].join(""));
    println!("{}", vec![format!("{}", "[Summary]")].join(""));
    println!("{}", vec![format!("{}", "Features covered:")].join(""));
    println!("{}", vec![format!("{}", "- DOC and COMMENT")].join(""));
    println!("{}", vec![format!("{}", "- DEFINE/RETURN/CALL (with and without args)")].join(""));
    println!("{}", vec![format!("{}", "- IF/ELSE IF/ELSE")].join(""));
    println!("{}", vec![format!("{}", "- WHILE and FOR IN RANGE")].join(""));
    println!("{}", vec![format!("{}", "- BREAK and CONTINUE")].join(""));
    println!("{}", vec![format!("{}", "- Arrays: literal, APPEND, index set/read, LENGTH OF")].join(""));
    println!("{}", vec![format!("{}", "- Types: int, array[int as usize], void")].join(""));
}

fn main() {
    /* Cross-language Unilingua TUI showcase */
    // This script is designed to be cross-target friendly and showcase core Unilingua features.
    print_header();
    let mut page = 1;
    while page <= 3 {
        show_menu(page);
        if page == 1 {
            run_algorithms_panel();
        }
        else if page == 2 {
            run_scores_panel();
        }
        else {
            run_prime_panel(25);
        }
        page += 1;
    }
    run_footer();
}
