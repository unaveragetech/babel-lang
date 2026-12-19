#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct { int* data; int len; int cap; } IntList;

IntList _babel_list_from_array(const int* data, int len) {
    IntList list;
    list.len = len;
    list.cap = len > 0 ? len : 1;
    list.data = (int*)malloc(sizeof(int) * list.cap);
    for (int i = 0; i < len; ++i) list.data[i] = data[i];
    return list;
}

void _babel_list_append(IntList* list, int item) {
    if (list->len >= list->cap) {
        list->cap *= 2;
        list->data = (int*)realloc(list->data, sizeof(int) * list->cap);
    }
    list->data[list->len++] = item;
}

IntList _babel_range(int start, int end, int step) {
    IntList list = _babel_list_from_array(NULL, 0);
    if (step == 0) return list;
    if (step > 0) {
        for (int value = start; value <= end; value += step) _babel_list_append(&list, value);
    } else {
        for (int value = start; value >= end; value += step) _babel_list_append(&list, value);
    }
    return list;
}

void _babel_print_list(IntList list) {
    printf("[");
    for (int i = 0; i < list.len; ++i) {
        if (i) printf(", ");
        printf("%d", list.data[i]);
    }
    printf("]");
}

IntList MEM_NEW(int size) {
    IntList list;
    list.len = size;
    list.cap = size > 0 ? size : 1;
    list.data = (int*)malloc(sizeof(int) * list.cap);
    for (int i = 0; i < list.len; ++i) list.data[i] = 0;
    return list;
}

int MEM_GET(IntList buf, int idx) {
    return buf.data[idx];
}

int MEM_SET(IntList buf, int idx, int value) {
    buf.data[idx] = value;
    return value;
}

int MEM_LEN(IntList buf) {
    return buf.len;
}

typedef struct Counter {
    int value;
} Counter;

Counter Counter_new(int seed) {
    Counter self;
    self.value = seed;
    return self;
}

int Counter_inc(Counter* self, int delta) {
    self->value = self->value + delta;
    return self->value;
}

int main(void) {
    Counter c = Counter_new(10);
    printf("%s", "Counter=");
    printf("%d", Counter_inc(&c, 5));
    printf("\n");
    return 0;
}
