from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple, NamedTuple, Set, Any
from dataclasses import dataclass, field
from enum import Enum, auto

class BlockType(Enum):
    FUNCTION = auto()
    IF = auto()
    WHILE = auto()
    FOR = auto()
    CLASS = auto()
    OTHER = auto()

@dataclass
class Block:
    type: BlockType
    name: str
    start_line: int
    indent_level: int
    metadata: Dict[str, any] = None  # For language-specific block data

class LineInfo(NamedTuple):
    content: str
    indent_level: int
    block: Optional[Block] = None

class LanguageStyle:
    """Defines language-specific formatting preferences"""
    def __init__(self):
        self.indent_char = " "
        self.indent_size = 4
        self.line_ending = ""  # Language-specific line endings (e.g., semicolon)
        self.continuation_chars: Set[str] = set()  # Characters that indicate line continuation
        self.block_start = ""  # Block start character (e.g., '{' or ':')
        self.block_end = ""  # Block end character (e.g., '}' or empty for Python)
        self.comment_single = "#"  # Single line comment marker
        self.comment_multi_start = '"""'  # Multi-line comment start
        self.comment_multi_end = '"""'  # Multi-line comment end
        self.string_quotes = ['"', "'"]  # Valid string quote characters
        self.variable_declaration = ""  # Variable declaration keyword (e.g., 'let', 'var')

class BaseRules(ABC):
    def __init__(self, style: Optional[LanguageStyle] = None):
        self.style = style or LanguageStyle()
        self.indent_level = 0
        self.indent_stack: List[Block] = []
        self.variables = set()
        self.current_line = 0
        self.lines_info: List[LineInfo] = []
        self.max_indent = 8  # Maximum allowed indent level
        self.current_block_level = 0
        self.block_stack = []
        self.delayed_actions = []  # Actions to perform after current line processing

    def reset(self):
        """Reset the internal state."""
        self.indent_level = 0
        self.indent_stack.clear()
        self.variables.clear()
        self.current_line = 0
        self.lines_info.clear()

    @property
    def indent(self) -> str:
        """Get the current indentation string."""
        return self.get_indent_str(self.indent_level)

    def get_indent_str(self, level: int) -> str:
        """Get indentation string for a specific level."""
        return "    " * min(level, self.max_indent)

    def push_block(self, block_type: BlockType, name: str = "") -> None:
        """Push a new block onto the stack."""
        self.indent_level += 1
        block = Block(
            type=block_type,
            name=name,
            start_line=self.current_line,
            indent_level=self.indent_level
        )
        self.indent_stack.append(block)

    def pop_block(self) -> Optional[Block]:
        """Pop the current block from the stack."""
        if self.indent_stack:
            block = self.indent_stack.pop()
            self.indent_level = block.indent_level - 1 if self.indent_stack else 0
            return block
        return None

    def add_line(self, content: str, block_type: Optional[BlockType] = None) -> None:
        """Add a line with proper indentation."""
        self.current_line += 1
        current_block = self.indent_stack[-1] if self.indent_stack else None
        self.lines_info.append(LineInfo(
            content=content,
            indent_level=self.indent_level,
            block=current_block
        ))
    
    def push_scope(self, name: str):
        self.current_scope.append(name)
        self.indent_level += 1
        self.indent_stack.append(self.indent_level)
    
    def pop_scope(self):
        if self.current_scope:
            self.current_scope.pop()
        if self.indent_stack:
            self.indent_level = self.indent_stack.pop()
        else:
            self.indent_level = max(0, self.indent_level - 1)

    @abstractmethod
    def transform_function_def(self, name: str, args: str, return_type: Optional[str] = None) -> str:
        pass

    @abstractmethod
    def transform_return(self, expr: str) -> str:
        pass

    @abstractmethod
    def transform_if(self, condition: str) -> str:
        pass

    @abstractmethod
    def transform_while(self, condition: str) -> str:
        pass

    @abstractmethod
    def transform_print(self, expr: str) -> str:
        pass

    @abstractmethod
    def transform_variable_assignment(self, var: str, value: str, is_declaration: bool = False) -> str:
        pass

    @abstractmethod
    def transform_expression(self, expr: str) -> str:
        pass

    @abstractmethod
    def transform_elif(self, condition: str) -> str:
        pass

    @abstractmethod
    def transform_else(self) -> str:
        pass

    @abstractmethod
    def transform_for(self, var: str, iterable: str) -> str:
        pass

    @abstractmethod
    def transform_block_end(self, block_type: str) -> str:
        pass

    @abstractmethod
    def get_file_header(self) -> List[str]:
        pass

    @abstractmethod
    def get_file_footer(self) -> List[str]:
        pass

    def format_doc(self, doc: str) -> str:
        """Format documentation string according to language conventions"""
        pass

    def validate_indentation(self) -> bool:
        """Validate that indentation follows language rules."""
        for i, line_info in enumerate(self.lines_info):
            if line_info.indent_level > self.max_indent:
                return False
            if i > 0:
                prev_indent = self.lines_info[i-1].indent_level
                if line_info.indent_level > prev_indent + 1:
                    return False
        return True

    def get_block_structure(self) -> Dict[int, List[Block]]:
        """Get a map of line numbers to blocks for validation."""
        block_map: Dict[int, List[Block]] = {}
        for line_info in self.lines_info:
            if line_info.block:
                if line_info.block.start_line not in block_map:
                    block_map[line_info.block.start_line] = []
                block_map[line_info.block.start_line].append(line_info.block)
        return block_map