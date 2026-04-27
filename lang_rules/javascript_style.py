"""Defines JavaScript-specific language style and formatting rules."""

from .base_rules import LanguageStyle

class JavaScriptStyle(LanguageStyle):
    def __init__(self):
        super().__init__()
        # Indentation
        self.indent_char = " "
        self.indent_size = 4
        
        # Line endings
        self.line_ending = ";"
        self.continuation_chars = {"{", "(", "[", "\\", "=>"}
        
        # Block syntax
        self.block_start = "{"
        self.block_end = "}"
        
        # Comments
        self.comment_single = "//"
        self.comment_multi_start = "/**"
        self.comment_multi_end = "*/"
        
        # String literals
        self.string_quotes = ['"', "'", "`"]  # Including template literals
        
        # Variable handling
        self.variable_declaration = "let"  # Default to let, can also be const/var
        self.const_declaration = "const"
        self.export_keyword = "export"
        
        # JavaScript-specific formatting
        self.function_def = "function"
        self.arrow_function = "=>"
        self.class_def = "class"
        self.strict_mode = "'use strict';"
        self.module_imports = True
        self.async_keywords = {"async", "await"}
        self.code_block_types = {
            "if", "else", "else if",
            "for", "while", "do",
            "try", "catch", "finally",
            "switch", "case", "default",
            "function", "class",
            "async function"
        }
        
        # Type-related (for JSDoc)
        self.jsdoc_types = {
            "string": "string",
            "number": "number",
            "boolean": "boolean",
            "object": "Object",
            "array": "Array",
            "function": "Function",
            "any": "*"
        }
        
        # Console methods
        self.console_methods = {
            "print": "log",
            "error": "error",
            "warn": "warn",
            "info": "info",
            "debug": "debug"
        }