'use strict';

function _unilingua_range(start, end, step = 1) {
    const values = [];
    if (step === 0) { throw new Error('RANGE step cannot be 0'); }
    if (step > 0) {
        for (let value = start; value <= end; value += step) values.push(value);
    } else {
        for (let value = start; value >= end; value += step) values.push(value);
    }
    return values;
}

function print_header(): void {
    console.log("============================================");
    console.log("      UNILINGUA CROSS-LANG TERMINAL SHOWCASE    ");
    console.log("============================================");
}

function add(a: number, b: number): number {
    return a + b;
}

function show_menu(page: number): void {
    console.log("");
    console.log("[MAIN MENU]");
    if (page == 1) {
        console.log("1) Algorithms Panel");
        console.log("2) Scores Panel");
        console.log("3) Prime Scanner Panel");
    }
    else if (page == 2) {
        console.log("1) Detail: recursion and loops");
        console.log("2) Detail: arrays and aggregation");
        console.log("3) Detail: control flow and guards");
    }
    else {
        console.log("1) Exit summary");
        console.log("2) Output complete");
        console.log("3) Thank you for testing Unilingua");
    }
}

function run_algorithms_panel(): void {
    console.log("");
    console.log("[Algorithms Panel]");
    let x: number = 84;
    let y: number = 15;
    let sum: number = add(x, y);
    let diff: number = x - y;
    let product: number = x * y;
    let rem: number = x % y;
    console.log("x=" + x + ", y=" + y);
    console.log("sum=" + sum + ", diff=" + diff);
    console.log("product=" + product + ", remainder=" + rem);
}

function run_scores_panel(): void {
    console.log("");
    console.log("[Scores Panel]");
    let scores: number[] = [78, 85, 91];
    scores.push(88);
    scores[0] = 80;
    let count: number = scores.length;
    let total: number = 0;
    let i: number = 0;
    while (i < count) {
        total += scores[i];
        i += 1;
    }
    let avg: number = total / count;
    console.log("scores=" + scores);
    console.log("count=" + count + ", total=" + total + ", avg=" + avg);
    if (avg >= 90) {
        console.log("classification=HONORS");
    }
    else {
        console.log("classification=STANDARD");
    }
    console.log("high band entries:");
    let j: number = 0;
    while (j < count) {
        let s: number = scores[j];
        if (s < 85) {
            j += 1;
            continue;
        }
        console.log(" - " + s);
        j += 1;
    }
}

function run_prime_panel(limit: number): void {
    console.log("");
    console.log("[Prime Scanner Panel]");
    console.log("scan limit=" + limit);
    for (const p of _unilingua_range(1, limit, 1)) {
        if (p == 9) {
            continue;
        }
        if (p > 19) {
            break;
        }
        if (p % 2 != 0) {
            console.log("prime=" + p);
        }
    }
}

function run_footer(): void {
    console.log("");
    console.log("[Summary]");
    console.log("Features covered:");
    console.log("- DOC and COMMENT");
    console.log("- DEFINE/RETURN/CALL (with and without args)");
    console.log("- IF/ELSE IF/ELSE");
    console.log("- WHILE and FOR IN RANGE");
    console.log("- BREAK and CONTINUE");
    console.log("- Arrays: literal, APPEND, index set/read, LENGTH OF");
    console.log("- Types: int, array[int], void");
}

/* Cross-language Unilingua TUI showcase */
// This script is designed to be cross-target friendly and showcase core Unilingua features.
print_header();
let page: number = 1;
while (page <= 3) {
    show_menu(page);
    if (page == 1) {
        run_algorithms_panel();
    }
    else if (page == 2) {
        run_scores_panel();
    }
    else {
        run_prime_panel(25);
    }
    page += 1;
}
run_footer();
