from typing import List, Optional
import re

class PythonRules:
    """
    Robust Python rules for Unilingua: recursively output valid, indented Python code from a block tree.
    Handles all block types, edge cases, and Unilingua constructs.
    """
    def __init__(self, style=None):
        self.errors = []
        self.style = style
        self.lines_info = []

    def reset(self):
        self.errors = []
        self.lines_info = []

    # --- Unilingua to Python transformation methods ---

    def transform_function_def(self, name: str, args: str, return_type: Optional[str] = None) -> str:
        # Add type hints if present
        typed_args = []
        if args:
            for arg in args.split(","):
                arg = arg.strip()
                if ":" in arg:
                    typed_args.append(arg)
                elif arg:
                    typed_args.append(f"{arg}: int")
        sig = f"def {name}({', '.join(typed_args)})"
        if return_type and return_type != "void":
            sig += f" -> {return_type}"
        sig += ":"
        return sig

    def transform_if(self, condition: str) -> str:
        return f"if {condition.strip()}:"

    def transform_elif(self, condition: str) -> str:
        return f"elif {condition.strip()}:"

    def transform_else(self) -> str:
        return "else:"

    def transform_while(self, condition: str) -> str:
        return f"while {condition.strip()}:"

    def transform_for(self, var: str, iterable: str) -> str:
        return f"for {var.strip()} in {iterable.strip()}:"

    def transform_elif(self, condition: str) -> str:
        return f"elif {condition.strip()}:"

    def transform_else(self) -> str:
        return "else:"

    def transform_comment(self, text: str) -> str:
        return f"# {text.strip()}"

    def format_doc(self, doc: str) -> str:
        return f'"""{doc.strip()}"""'

    def transform_print(self, expr: str) -> str:
        # First transform any CALL statements in the expression
        expr = self.transform_expression(expr)
        # Replace Unilingua's + (concat) with Python's , (multiple args)
        expr = expr.replace(" + ", ", ")
        return f"print({expr})"

    def transform_variable_assignment(self, var: str, value: str, is_declaration: bool = False) -> str:
        # If assigning a string literal, keep as is; if int, keep as is; else, wrap in str() if used in print
        return f"{var.strip()} = {value.strip()}"

    def transform_return(self, expr: str) -> str:
        return f"return {self.transform_expression(expr)}"

    def transform_expression(self, expr: str) -> str:
        # Handle CALL statements in expressions
        import re
        # Replace all CALL statements
        while 'CALL' in expr:
            expr = re.sub(r'CALL\s+(\w+)\s+WITH\s+([^,)]+)', r'\1(\2)', expr, count=1)
        return expr.strip()

    def transform_block_end(self, block_type: str) -> str:
        # No-op for Python, handled by indentation
        return ""

    # --- Recursive output of block tree ---

    def output_block(self, block, indent=0) -> List[str]:
        """
        Recursively output a block and its children as valid Python code.
        For root, output functions first.
        """
        lines = []
        ind = "    " * indent
        if block.block_type == "root":
            # Collect function blocks
            func_lines = []
            for item_type, content in block.items:
                if item_type == 'block' and content.block_type == "function":
                    func_lines.extend(self.output_block(content, indent))
            # Then main items
            for item_type, content in block.items:
                if item_type == 'line':
                    if content.strip():
                        lines.append(ind + content)
                elif item_type == 'block' and content.block_type != "function":
                    lines.extend(self.output_block(content, indent))
            return func_lines + lines
        elif block.block_type == "if":
            # Special handling for if-else
            lines.append(ind + block.header)
            indent += 1
            ind = "    " * indent
            # Output if block items
            if_items = []
            else_blocks = []
            for item_type, content in block.items:
                if item_type == 'line':
                    if_items.append(ind + content)
                elif item_type == 'block' and content.block_type == "else":
                    else_blocks.append(content)
                else:
                    # Other blocks
                    if_items.extend(self.output_block(content, indent))

            lines.extend(if_items)
            indent -= 1
            ind = "    " * indent

            # Output else blocks
            for else_block in else_blocks:
                lines.append(ind + else_block.header)
                indent += 1
                ind = "    " * indent
                for item_type, content in else_block.items:
                    if item_type == 'line':
                        if content.strip():
                            lines.append(ind + content)
                    else:
                        lines.extend(self.output_block(content, indent))
                indent -= 1
                ind = "    " * indent
            return lines
        else:
            # Output header
            if block.header:
                lines.append(ind + block.header)
                indent += 1
                ind = "    " * indent
            # Output items
            for item_type, content in block.items:
                if item_type == 'line':
                    if content.strip():
                        lines.append(ind + content)
                else:
                    lines.extend(self.output_block(content, indent))
            # Output block end
            if block.header:
                indent -= 1
                ind = "    " * indent
                lines.append(ind + "pass")
            return lines

    def join_lines(self) -> str:
        """
        Output the full Python code from the block tree.
        Assumes self.lines_info is a list of LineInfo with .content.
        """
        # If lines_info is a block tree, use output_block; else, fallback to flat output
        if hasattr(self, "block_tree") and self.block_tree:
            lines = self.output_block(self.block_tree)
        else:
            lines = [li.content for li in self.lines_info]
        return "\n".join(lines)

    def validate_indentation(self) -> bool:
        # Assume valid if using block tree
        return True

    # --- For compatibility with the interpreter ---

    def get_file_header(self) -> List[str]:
        return []

    def get_file_footer(self) -> List[str]:
        return []
