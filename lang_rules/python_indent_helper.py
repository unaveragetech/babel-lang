class PythonIndentHelper:
    """
    Smart helper to track and correctly indent lines for Python code.
    Usage:
        helper = PythonIndentHelper()
        for line in lines:
            indented = helper.process_line(line)
            output.append(indented)
    """
    def __init__(self, indent_str="    "):
        self.indent_str = indent_str
        self.indent_level = 0
        self.stack = []

    def process_line(self, line: str) -> str:
        stripped = line.lstrip()
        # Dedent on block end (blank line or END ...)
        if not stripped:
            # Only dedent if inside a block
            if self.stack:
                self.indent_level = self.stack.pop()
            return ""
        # Function or class definition resets indent
        if stripped.startswith("def ") or stripped.startswith("class "):
            self.indent_level = 0
            self.stack = []
            result = stripped
            self.indent_level = 1
            return result
        # Block start (ends with :)
        if stripped.endswith(":"):
            result = self.indent_str * self.indent_level + stripped
            self.stack.append(self.indent_level)
            self.indent_level += 1
            return result
        # Normal line
        return self.indent_str * self.indent_level + stripped

    def reset(self):
        self.indent_level = 0
        self.stack = []
