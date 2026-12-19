# Babel IDE Features and Workflow

This document summarizes the current IDE experience and how to use newly added capabilities effectively.

## Core Views

- **Compiled**: generated target-language output for selected target
- **Output**: runtime output and backend/toolchain messages
- **Diagnostics**: strict-check diagnostics and type guidance
- **AI Tutor**: docs-grounded Q&A with verification notes
- **Sequence**: full pipeline trace for each run (non-truncated)
- **Playground**: visual block composition and flow prototyping
- **Docs**: in-IDE browsing of repository documentation
- **Notebook**: curated learning and workflow cells

## Recommended Run Loop

1. Write Babel source
2. Run (`Run` button or `Ctrl/Cmd + Enter`)
3. Inspect **Sequence** first for pipeline-level context
4. Resolve issues in **Diagnostics**
5. Verify generated code in **Compiled**
6. Validate behavior in **Output**

## Playground

The Playground supports:

- drag/drop from block palette
- reordering blocks by dragging
- inline value editing
- inline template editing
- connected series preview
- export to editor

### Export behavior

- **Babel blocks** are exported as executable Babel source.
- **Non-Babel blocks** are exported as `COMMENT` lines (design intent + notes preserved).

## Cross-Target Authoring Tips

- Prefer explicit annotations for shared logic (`int`, `string`, `array[int]`, etc.)
- Use `check --strict` before native/static targets
- Review generated code for target-specific details (naming remaps, array lowering)

## Recent Additions Covered

- full Sequence trace output
- visual Playground tab
- enhanced cross-target class/memory workflows
- safer reserved-keyword handling in generated static/native targets
- improved Rust array borrow semantics in generated output
