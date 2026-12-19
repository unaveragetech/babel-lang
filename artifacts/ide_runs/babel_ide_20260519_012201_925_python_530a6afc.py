from typing import Any

def _babel_join(*parts):
    return ''.join(str(part) for part in parts)

print(_babel_join("Hello, World!"))
