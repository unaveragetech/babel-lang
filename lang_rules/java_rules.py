from typing import List, Optional

class JavaRules:
    def __init__(self, style=None):
        self.errors = []
        self.style = style

    def reset(self):
        self.errors = []

    def transform_comment(self, text: str) -> str:
        return f"// {text}"

    def transform_print(self, expr: str) -> str:
        return f'System.out.println({expr});'

    def transform_variable_assignment(self, var: str, value: str, is_declaration: bool = False) -> str:
        # For simplicity, assume all are int
        return f"int {var} = {value};"

    def transform_function_def(self, name: str, args: str, return_type: Optional[str] = None) -> str:
        if return_type is None:
            return_type = "int"
        # Convert Unilingua/Python-style args to Java-style
        java_args = []
        if args:
            for arg in args.split(","):
                arg = arg.strip()
                if ":" in arg:
                    n, t = [x.strip() for x in arg.split(":")]
                    java_args.append(f"{t} {n}")
                elif arg:
                    java_args.append(f"int {arg}")
        arg_str = ", ".join(java_args)
        return f"public static {return_type} {name}({arg_str}) " + "{"

    def transform_return(self, expr: str) -> str:
        return f"return {expr};"

    def transform_if(self, condition: str) -> str:
        return f"if ({condition}) " + "{"

    def transform_elif(self, condition: str) -> str:
        return f"else if ({condition}) " + "{"

    def transform_else(self) -> str:
        return "else {"

    def transform_while(self, condition: str) -> str:
        return f"while ({condition}) " + "{"

    def transform_for(self, var: str, iterable: str) -> str:
        # Assume iterable is range, but for Java, use for each
        return f"for (int {var} : {iterable}) " + "{"

    def transform_block_end(self, block_type: str) -> str:
        return "}"

    def transform_expression(self, expr: str) -> str:
        # Handle CALL statements in expressions
        import re
        # Replace CALL function WITH args with function(args)
        expr = re.sub(r'CALL\s+(\w+)\s+WITH\s+(.+)', r'\1(\2)', expr)
        return expr

    def format_doc(self, doc: str) -> str:
        return f'/* {doc} */'

    def get_file_header(self) -> List[str]:
        return []

    def get_file_footer(self) -> List[str]:
        return []

    def output_block(self, block, indent=0) -> List[str]:
        lines = []
        ind = "    " * indent
        if block.block_type == "root":
            # Output class header
            lines.append("public class Output {")
            indent += 1
            ind = "    " * indent
            # Output functions
            for item_type, content in block.items:
                if item_type == 'block' and content.block_type == "function":
                    lines.extend(self.output_block(content, indent))
            # Output main method
            lines.append(ind + "public static void main(String[] args) {")
            indent += 1
            ind = "    " * indent
            for item_type, content in block.items:
                if item_type == 'line':
                    if content.strip():
                        lines.append(ind + content)
                elif item_type == 'block' and content.block_type != "function":
                    lines.extend(self.output_block(content, indent))
            indent -= 1
            ind = "    " * indent
            lines.append(ind + "}")
            indent -= 1
            ind = "    " * indent
            lines.append("}")
            return lines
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
            lines.append(ind + "}")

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
                lines.append(ind + "}")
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
                lines.append(ind + "}")
            return lines

    def join_lines(self) -> str:
        if hasattr(self, "block_tree") and self.block_tree:
            lines = self.output_block(self.block_tree)
        else:
            lines = []
        return "\n".join(lines)

    def validate_indentation(self) -> bool:
        return True
        return True
