#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct { int* data; int len; int cap; } IntList;

IntList _unilingua_list_from_array(const int* data, int len) {
    IntList list;
    list.len = len;
    list.cap = len > 0 ? len : 1;
    list.data = (int*)malloc(sizeof(int) * list.cap);
    for (int i = 0; i < len; ++i) list.data[i] = data[i];
    return list;
}

void _unilingua_list_append(IntList* list, int item) {
    if (list->len >= list->cap) {
        list->cap *= 2;
        list->data = (int*)realloc(list->data, sizeof(int) * list->cap);
    }
    list->data[list->len++] = item;
}

IntList _unilingua_range(int start, int end, int step) {
    IntList list = _unilingua_list_from_array(NULL, 0);
    if (step == 0) return list;
    if (step > 0) {
        for (int value = start; value <= end; value += step) _unilingua_list_append(&list, value);
    } else {
        for (int value = start; value >= end; value += step) _unilingua_list_append(&list, value);
    }
    return list;
}

void _unilingua_print_list(IntList list) {
    printf("[");
    for (int i = 0; i < list.len; ++i) {
        if (i) printf(", ");
        printf("%d", list.data[i]);
    }
    printf("]");
}

void print_header() {
    printf("%s", "============================================");
    printf("\n");
    printf("%s", "      UNILINGUA CROSS-LANG TERMINAL SHOWCASE    ");
    printf("\n");
    printf("%s", "============================================");
    printf("\n");
}

int add(int a, int b) {
    return a + b;
}

void show_menu(int page) {
    printf("%s", "");
    printf("\n");
    printf("%s", "[MAIN MENU]");
    printf("\n");
    if (page == 1) {
        printf("%s", "1) Algorithms Panel");
        printf("\n");
        printf("%s", "2) Scores Panel");
        printf("\n");
        printf("%s", "3) Prime Scanner Panel");
        printf("\n");
    }
    else if (page == 2) {
        printf("%s", "1) Detail: recursion and loops");
        printf("\n");
        printf("%s", "2) Detail: arrays and aggregation");
        printf("\n");
        printf("%s", "3) Detail: control flow and guards");
        printf("\n");
    }
    else {
        printf("%s", "1) Exit summary");
        printf("\n");
        printf("%s", "2) Output complete");
        printf("\n");
        printf("%s", "3) Thank you for testing Unilingua");
        printf("\n");
    }
}

void run_algorithms_panel() {
    printf("%s", "");
    printf("\n");
    printf("%s", "[Algorithms Panel]");
    printf("\n");
    int x = 84;
    int y = 15;
    int sum = add(x, y);
    int diff = x - y;
    int product = x * y;
    int rem = x % y;
    printf("%s", "x=");
    printf("%d", x);
    printf("%s", ", y=");
    printf("%d", y);
    printf("\n");
    printf("%s", "sum=");
    printf("%d", sum);
    printf("%s", ", diff=");
    printf("%d", diff);
    printf("\n");
    printf("%s", "product=");
    printf("%d", product);
    printf("%s", ", remainder=");
    printf("%d", rem);
    printf("\n");
}

void run_scores_panel() {
    printf("%s", "");
    printf("\n");
    printf("%s", "[Scores Panel]");
    printf("\n");
    IntList scores = _unilingua_list_from_array((int[]){78, 85, 91}, 3);
    _unilingua_list_append(&scores, 88);
    scores.data[0] = 80;
    int count = scores.len;
    int total = 0;
    int i = 0;
    while (i < count) {
        total += scores.data[i];
        i += 1;
    }
    int avg = total / count;
    printf("%s", "scores=");
    _unilingua_print_list(scores);
    printf("\n");
    printf("%s", "count=");
    printf("%d", count);
    printf("%s", ", total=");
    printf("%d", total);
    printf("%s", ", avg=");
    printf("%d", avg);
    printf("\n");
    if (avg >= 90) {
        printf("%s", "classification=HONORS");
        printf("\n");
    }
    else {
        printf("%s", "classification=STANDARD");
        printf("\n");
    }
    printf("%s", "high band entries:");
    printf("\n");
    int j = 0;
    while (j < count) {
        int s = scores.data[j];
        if (s < 85) {
            j += 1;
            continue;
        }
        printf("%s", " - ");
        printf("%d", s);
        printf("\n");
        j += 1;
    }
}

void run_prime_panel(int limit) {
    printf("%s", "");
    printf("\n");
    printf("%s", "[Prime Scanner Panel]");
    printf("\n");
    printf("%s", "scan limit=");
    printf("%d", limit);
    printf("\n");
    IntList _unilingua_range_p_90 = _unilingua_range(1, limit, 1);
    for (int _i = 0; _i < _unilingua_range_p_90.len; ++_i) {
        int p = _unilingua_range_p_90.data[_i];
        if (p == 9) {
            continue;
        }
        if (p > 19) {
            break;
        }
        if (p % 2 != 0) {
            printf("%s", "prime=");
            printf("%d", p);
            printf("\n");
        }
    }
}

void run_footer() {
    printf("%s", "");
    printf("\n");
    printf("%s", "[Summary]");
    printf("\n");
    printf("%s", "Features covered:");
    printf("\n");
    printf("%s", "- DOC and COMMENT");
    printf("\n");
    printf("%s", "- DEFINE/RETURN/CALL (with and without args)");
    printf("\n");
    printf("%s", "- IF/ELSE IF/ELSE");
    printf("\n");
    printf("%s", "- WHILE and FOR IN RANGE");
    printf("\n");
    printf("%s", "- BREAK and CONTINUE");
    printf("\n");
    printf("%s", "- Arrays: literal, APPEND, index set/read, LENGTH OF");
    printf("\n");
    printf("%s", "- Types: int, array.data[int], void");
    printf("\n");
}

int main(void) {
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
