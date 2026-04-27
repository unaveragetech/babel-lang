from typing import List, Optional

class JavaScriptRules:
    def __init__(self, style=None):
        self.errors = []
        self.style = style

    def reset(self):
        self.errors = []

    def format_doc(self, doc: str) -> str:
        return f'/* {doc} */'

    def transform_function_def(self, name: str, args: str, return_type: Optional[str] = None) -> str:
        simple_args = []
        if args:
            for arg in args.split(','):
                arg = arg.strip()
                if ':' in arg:
                    simple_args.append(arg.split(':')[0].strip())
                else:
                    simple_args.append(arg)
        return f"function {name}({', '.join(simple_args)}) {{"

    def transform_return(self, expr: str) -> str:
        return f"return {expr};"

    def transform_if(self, condition: str) -> str:
        return f"if ({condition}) {{"

    def transform_elif(self, condition: str) -> str:
        return f"else if ({condition}) {{"

    def transform_else(self) -> str:
        return "else {"

    def transform_while(self, condition: str) -> str:
        return f"while ({condition}) {{"

    def transform_for(self, var: str, iterable: str) -> str:
        return f"for (let {var} of {iterable}) {{"

    def transform_print(self, expr: str) -> str:
        return f"console.log({expr});"

    def transform_variable_assignment(self, var: str, value: str, is_declaration: bool = False) -> str:
        return f"let {var} = {value};"

    def transform_expression(self, expr: str) -> str:
        return expr

    def transform_comment(self, text: str) -> str:
        return f"// {text}"

    def transform_block_end(self, block_type: str) -> str:
        return "}"

    def get_file_header(self) -> List[str]:
        return ["'use strict';"]

    def get_file_footer(self) -> List[str]:
        return []

    def output_block(self, block, indent=0) -> List[str]:
        lines = []
        ind = "    " * indent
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