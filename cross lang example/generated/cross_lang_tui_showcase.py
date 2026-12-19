from typing import Any

def _babel_join(*parts):
    return ''.join(str(part) for part in parts)

def _babel_concat(*parts):
    '''Babel concatenation with automatic type conversion'''
    result = ''
    for part in parts:
        result += str(part)
    return result

def _babel_len(obj):
    '''Safe length function that always uses built-in len'''
    return __builtins__['len'](obj) if isinstance(__builtins__, dict) else __builtins__.len(obj)

class _BabelPointer:
    def __init__(self, env, name):
        self._env = env
        self._name = name

    def get(self):
        return self._env[self._name]

    def set(self, value):
        self._env[self._name] = value


def _babel_set_deref(pointer, value):
    pointer.set(value)

def print_header():
    print(_babel_join("============================================"))
    print(_babel_join("      BABEL CROSS-LANG TERMINAL SHOWCASE    "))
    print(_babel_join("============================================"))

def add(a: int, b: int) -> int:
    return a + b

def show_menu(page: int):
    print(_babel_join(""))
    print(_babel_join("[MAIN MENU]"))
    if page == 1:
        print(_babel_join("1) Algorithms Panel"))
        print(_babel_join("2) Scores Panel"))
        print(_babel_join("3) Prime Scanner Panel"))
    elif page == 2:
        print(_babel_join("1) Detail: recursion and loops"))
        print(_babel_join("2) Detail: arrays and aggregation"))
        print(_babel_join("3) Detail: control flow and guards"))
    else:
        print(_babel_join("1) Exit summary"))
        print(_babel_join("2) Output complete"))
        print(_babel_join("3) Thank you for testing Babel"))

def run_algorithms_panel():
    print(_babel_join(""))
    print(_babel_join("[Algorithms Panel]"))
    x = 84
    y = 15
    sum = add(x, y)
    diff = x - y
    product = x * y
    rem = x % y
    print(_babel_join("x=", x, ", y=", y))
    print(_babel_join("sum=", sum, ", diff=", diff))
    print(_babel_join("product=", product, ", remainder=", rem))

def run_scores_panel():
    print(_babel_join(""))
    print(_babel_join("[Scores Panel]"))
    scores = [78, 85, 91]
    scores.append(88)
    scores[0] = 80
    count = _babel_len(scores)
    total = 0
    i = 0
    while i < count:
        total += scores[i]
        i += 1
    avg = total / count
    print(_babel_join("scores=", scores))
    print(_babel_join("count=", count, ", total=", total, ", avg=", avg))
    if avg >= 90:
        print(_babel_join("classification=HONORS"))
    else:
        print(_babel_join("classification=STANDARD"))
    print(_babel_join("high band entries:"))
    j = 0
    while j < count:
        s = scores[j]
        if s < 85:
            j += 1
            continue
        print(_babel_join(" - ", s))
        j += 1

def run_prime_panel(limit: int):
    print(_babel_join(""))
    print(_babel_join("[Prime Scanner Panel]"))
    print(_babel_join("scan limit=", limit))
    for p in range(1, limit + (1 if 1 > 0 else -1), 1):
        if p == 9:
            continue
        if p > 19:
            break
        if p % 2 != 0:
            print(_babel_join("prime=", p))

def run_footer():
    print(_babel_join(""))
    print(_babel_join("[Summary]"))
    print(_babel_join("Features covered:"))
    print(_babel_join("- DOC and COMMENT"))
    print(_babel_join("- DEFINE/RETURN/CALL (with and without args)"))
    print(_babel_join("- IF/ELSE IF/ELSE"))
    print(_babel_join("- WHILE and FOR IN RANGE"))
    print(_babel_join("- BREAK and CONTINUE"))
    print(_babel_join("- Arrays: literal, APPEND, index set/read, LENGTH OF"))
    print(_babel_join("- Types: int, array[int], void"))

"""Cross-language Babel TUI showcase"""
# This script is designed to be cross-target friendly and showcase core Babel features.
print_header()
page = 1
while page <= 3:
    show_menu(page)
    if page == 1:
        run_algorithms_panel()
    elif page == 2:
        run_scores_panel()
    else:
        run_prime_panel(25)
    page += 1
run_footer()
