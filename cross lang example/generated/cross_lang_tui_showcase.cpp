#include <iostream>
#include <sstream>
#include <string>
#include <vector>

std::vector<int> _unilingua_range(int start, int end, int step = 1) {
    std::vector<int> values;
    if (step == 0) { return values; }
    if (step > 0) {
        for (int value = start; value <= end; value += step) values.push_back(value);
    } else {
        for (int value = start; value >= end; value += step) values.push_back(value);
    }
    return values;
}

std::string _unilingua_text(const std::vector<int>& values) {
    std::ostringstream out;
    out << "[";
    for (size_t i = 0; i < values.size(); ++i) {
        if (i) out << ", ";
        out << values[i];
    }
    out << "]";
    return out.str();
}

template <typename T>
std::string _unilingua_text(const T& value) {
    std::ostringstream out;
    out << value;
    return out.str();
}

template <typename... Parts>
std::string _unilingua_join(const Parts&... parts) {
    std::string result;
    ((result += _unilingua_text(parts)), ...);
    return result;
}

void print_header() {
    std::cout << _unilingua_join("============================================") << std::endl;
    std::cout << _unilingua_join("      UNILINGUA CROSS-LANG TERMINAL SHOWCASE    ") << std::endl;
    std::cout << _unilingua_join("============================================") << std::endl;
}

int add(int a, int b) {
    return a + b;
}

void show_menu(int page) {
    std::cout << _unilingua_join("") << std::endl;
    std::cout << _unilingua_join("[MAIN MENU]") << std::endl;
    if (page == 1) {
        std::cout << _unilingua_join("1) Algorithms Panel") << std::endl;
        std::cout << _unilingua_join("2) Scores Panel") << std::endl;
        std::cout << _unilingua_join("3) Prime Scanner Panel") << std::endl;
    }
    else if (page == 2) {
        std::cout << _unilingua_join("1) Detail: recursion and loops") << std::endl;
        std::cout << _unilingua_join("2) Detail: arrays and aggregation") << std::endl;
        std::cout << _unilingua_join("3) Detail: control flow and guards") << std::endl;
    }
    else {
        std::cout << _unilingua_join("1) Exit summary") << std::endl;
        std::cout << _unilingua_join("2) Output complete") << std::endl;
        std::cout << _unilingua_join("3) Thank you for testing Unilingua") << std::endl;
    }
}

void run_algorithms_panel() {
    std::cout << _unilingua_join("") << std::endl;
    std::cout << _unilingua_join("[Algorithms Panel]") << std::endl;
    int x = 84;
    int y = 15;
    int sum = add(x, y);
    int diff = x - y;
    int product = x * y;
    int rem = x % y;
    std::cout << _unilingua_join("x=", x, ", y=", y) << std::endl;
    std::cout << _unilingua_join("sum=", sum, ", diff=", diff) << std::endl;
    std::cout << _unilingua_join("product=", product, ", remainder=", rem) << std::endl;
}

void run_scores_panel() {
    std::cout << _unilingua_join("") << std::endl;
    std::cout << _unilingua_join("[Scores Panel]") << std::endl;
    std::vector<int> scores = std::vector<int>{78, 85, 91};
    scores.push_back(88);
    scores[0] = 80;
    int count = scores.size();
    int total = 0;
    int i = 0;
    while (i < count) {
        total += scores[i];
        i += 1;
    }
    int avg = total / count;
    std::cout << _unilingua_join("scores=", scores) << std::endl;
    std::cout << _unilingua_join("count=", count, ", total=", total, ", avg=", avg) << std::endl;
    if (avg >= 90) {
        std::cout << _unilingua_join("classification=HONORS") << std::endl;
    }
    else {
        std::cout << _unilingua_join("classification=STANDARD") << std::endl;
    }
    std::cout << _unilingua_join("high band entries:") << std::endl;
    int j = 0;
    while (j < count) {
        int s = scores[j];
        if (s < 85) {
            j += 1;
            continue;
        }
        std::cout << _unilingua_join(" - ", s) << std::endl;
        j += 1;
    }
}

void run_prime_panel(int limit) {
    std::cout << _unilingua_join("") << std::endl;
    std::cout << _unilingua_join("[Prime Scanner Panel]") << std::endl;
    std::cout << _unilingua_join("scan limit=", limit) << std::endl;
    for (int p : RANGE 1 TO limit STEP 1) {
        if (p == 9) {
            continue;
        }
        if (p > 19) {
            break;
        }
        if (p % 2 != 0) {
            std::cout << _unilingua_join("prime=", p) << std::endl;
        }
    }
}

void run_footer() {
    std::cout << _unilingua_join("") << std::endl;
    std::cout << _unilingua_join("[Summary]") << std::endl;
    std::cout << _unilingua_join("Features covered:") << std::endl;
    std::cout << _unilingua_join("- DOC and COMMENT") << std::endl;
    std::cout << _unilingua_join("- DEFINE/RETURN/CALL (with and without args)") << std::endl;
    std::cout << _unilingua_join("- IF/ELSE IF/ELSE") << std::endl;
    std::cout << _unilingua_join("- WHILE and FOR IN RANGE") << std::endl;
    std::cout << _unilingua_join("- BREAK and CONTINUE") << std::endl;
    std::cout << _unilingua_join("- Arrays: literal, APPEND, index set/read, LENGTH OF") << std::endl;
    std::cout << _unilingua_join("- Types: int, array[int], void") << std::endl;
}

int main() {
    /* Cross-language Unilingua TUI showcase */
    // This script is designed to be cross-target friendly and showcase core Unilingua features.
    print_header();
    int page = 1;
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
    return 0;
}
