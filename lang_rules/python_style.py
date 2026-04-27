"""Defines Python-specific language style and formatting rules."""

from .base_rules import LanguageStyle

class PythonStyle(LanguageStyle):
    def __init__(self):
        super().__init__()
        # Indentation
        self.indent_char = " "
        self.indent_size = 4
        
        # Line continuation
        self.line_ending = ""  # Python doesn't use semicolons
        self.continuation_chars = {":", "\\", "(", "[", "{"}
        
        # Block syntax
        self.block_start = ":"
        self.block_end = ""  # Python uses indentation instead of explicit block ends
        
        # Comments
        self.comment_single = "#"
        self.comment_multi_start = '"""'
        self.comment_multi_end = '"""'
        
        # String literals
        self.string_quotes = ['"', "'"]
        
        # Variable handling
        self.variable_declaration = ""  # Python doesn't use explicit declaration
        
        # Python-specific formatting
        self.function_def = "def"
        self.class_def = "class"
        self.type_hint_separator = ": "
        self.return_type_separator = " -> "
        self.docstring_quote = '"""'
        self.string_format_type = "f"  # Use f-strings for string formatting
        self.boolean_values = {"True", "False", "None"}
        self.code_block_types = {
            "if", "elif", "else", 
            "for", "while",
            "try", "except", "finally",
            "with",
            "def", "class",
            "async def", "async for", "async with"
        }