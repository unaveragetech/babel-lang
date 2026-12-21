from typing import Any

def _unilingua_join(*parts):
    return ''.join(str(part) for part in parts)

def _unilingua_concat(*parts):
    '''Unilingua concatenation with automatic type conversion'''
    result = ''
    for part in parts:
        result += str(part)
    return result

def _unilingua_len(obj):
    '''Safe length function that always uses built-in len'''
    return __builtins__['len'](obj) if isinstance(__builtins__, dict) else __builtins__.len(obj)

class _UnilinguaPointer:
    def __init__(self, env, name):
        self._env = env
        self._name = name

    def get(self):
        return self._env[self._name]

    def set(self, value):
        self._env[self._name] = value


def _unilingua_set_deref(pointer, value):
    pointer.set(value)

def print_header():
    print(_unilingua_join("============================================"))
    print(_unilingua_join("      UNILINGUA CROSS-LANG TERMINAL SHOWCASE    "))
    print(_unilingua_join("============================================"))

def add(a: int, b: int) -> int:
    return a + b

def show_menu(page: int):
    print(_unilingua_join(""))
    print(_unilingua_join("[MAIN MENU]"))
    if page == 1:
        print(_unilingua_join("1) Algorithms Panel"))
        print(_unilingua_join("2) Scores Panel"))
        print(_unilingua_join("3) Prime Scanner Panel"))
    elif page == 2:
        print(_unilingua_join("1) Detail: recursion and loops"))
        print(_unilingua_join("2) Detail: arrays and aggregation"))
        print(_unilingua_join("3) Detail: control flow and guards"))
    else:
        print(_unilingua_join("1) Exit summary"))
        print(_unilingua_join("2) Output complete"))
        print(_unilingua_join("3) Thank you for testing Unilingua"))

def run_algorithms_panel():
    print(_unilingua_join(""))
    print(_unilingua_join("[Algorithms Panel]"))
    x = 84
    y = 15
    sum = add(x, y)
    diff = x - y
    product = x * y
    rem = x % y
    print(_unilingua_join("x=", x, ", y=", y))
    print(_unilingua_join("sum=", sum, ", diff=", diff))
    print(_unilingua_join("product=", product, ", remainder=", rem))

def run_scores_panel():
    print(_unilingua_join(""))
    print(_unilingua_join("[Scores Panel]"))
    scores = [78, 85, 91]
    scores.append(88)
    scores[0] = 80
    count = _unilingua_len(scores)
    total = 0
    i = 0
    while i < count:
        total += scores[i]
        i += 1
    avg = total / count
    print(_unilingua_join("scores=", scores))
    print(_unilingua_join("count=", count, ", total=", total, ", avg=", avg))
    if avg >= 90:
        print(_unilingua_join("classification=HONORS"))
    else:
        print(_unilingua_join("classification=STANDARD"))
    print(_unilingua_join("high band entries:"))
    j = 0
    while j < count:
        s = scores[j]
        if s < 85:
            j += 1
            continue
        print(_unilingua_join(" - ", s))
        j += 1

def run_prime_panel(limit: int):
    print(_unilingua_join(""))
    print(_unilingua_join("[Prime Scanner Panel]"))
    print(_unilingua_join("scan limit=", limit))
    for p in range(1, limit + (1 if 1 > 0 else -1), 1):
        if p == 9:
            continue
        if p > 19:
            break
        if p % 2 != 0:
            print(_unilingua_join("prime=", p))

def run_footer():
    print(_unilingua_join(""))
    print(_unilingua_join("[Summary]"))
    print(_unilingua_join("Features covered:"))
    print(_unilingua_join("- DOC and COMMENT"))
    print(_unilingua_join("- DEFINE/RETURN/CALL (with and without args)"))
    print(_unilingua_join("- IF/ELSE IF/ELSE"))
    print(_unilingua_join("- WHILE and FOR IN RANGE"))
    print(_unilingua_join("- BREAK and CONTINUE"))
    print(_unilingua_join("- Arrays: literal, APPEND, index set/read, LENGTH OF"))
    print(_unilingua_join("- Types: int, array[int], void"))

"""Cross-language Unilingua TUI showcase"""
# This script is designed to be cross-target friendly and showcase core Unilingua features.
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
