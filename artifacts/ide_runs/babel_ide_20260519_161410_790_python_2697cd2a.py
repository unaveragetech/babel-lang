from typing import Any

def _babel_join(*parts):
    return ''.join(str(part) for part in parts)

class Counter:
    def __init__(self, seed):
        self.value = seed

    def inc(self, delta) -> int:
        self.value = self.value + delta
        return self.value

c = Counter(10)
print(_babel_join("Counter=", c.inc(5)))
