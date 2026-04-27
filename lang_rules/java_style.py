from .base_rules import LanguageStyle

class JavaStyle(LanguageStyle):
    def __init__(self):
        self.string_quotes = ['"']
        self.comment_prefix = "//"
        self.docstring_quote = "/** */"
