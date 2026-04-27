from enum import Enum
from typing import Type, Optional
from .base_rules import BaseRules, LanguageStyle
from .python_rules import PythonRules
from .javascript_rules import JavaScriptRules
from .python_style import PythonStyle
from .javascript_style import JavaScriptStyle
from .java_rules import JavaRules
from .java_style import JavaStyle

class TargetLang(Enum):
    PYTHON = "python"
    JAVASCRIPT = "js"
    TYPESCRIPT = "ts"
    C = "c"
    CPP = "cpp"
    JAVA = "java"
    RUST = "rust"

    @property
    def style_class(self) -> Optional[Type[LanguageStyle]]:
        """Get the style class for this language."""
        return {
            TargetLang.PYTHON: PythonStyle,
            TargetLang.JAVASCRIPT: JavaScriptStyle,
            TargetLang.JAVA: JavaStyle,
            # Add other language styles as they're implemented
            # TargetLang.C: CStyle,
            # TargetLang.CPP: CPPStyle,
        }.get(self)

class RulesFactory:
    _rules_map = {
        TargetLang.PYTHON: PythonRules,
        TargetLang.JAVASCRIPT: JavaScriptRules,
        TargetLang.TYPESCRIPT: JavaScriptRules,
        TargetLang.JAVA: JavaRules,
        TargetLang.C: JavaScriptRules,
        TargetLang.CPP: JavaScriptRules,
        TargetLang.RUST: JavaScriptRules,
        # Add other language rules as they're implemented
    }

    @classmethod
    def create_rules(cls, target_lang: TargetLang) -> BaseRules:
        """Create language-specific rules for the target language."""
        rules_class = cls._rules_map.get(target_lang)
        if not rules_class:
            raise ValueError(f"No rules implemented for language: {target_lang.value}")
            
        # Create style instance if available
        if target_lang.style_class:
            style = target_lang.style_class()
            return rules_class(style)
        
        return rules_class()

    @classmethod
    def get_style(cls, target_lang: TargetLang) -> Optional[LanguageStyle]:
        """Get the style instance for the target language."""
        if target_lang.style_class:
            return target_lang.style_class()
        return None

    @classmethod
    def get_supported_languages(cls) -> list[str]:
        """Get list of languages with implemented rules."""
        supported = []
        for lang in TargetLang:
            if lang in cls._rules_map:
                status = "full" if lang.style_class else "partial"
                supported.append(f"{lang.value} ({status})")
        return supported
