# Babel Language Reference

Babel is a human-first language that can run directly through the Babel interpreter or compile to Python, JavaScript, and Java.

## Program Structure

```babel
COMMENT This is a comment
DOC This is documentation

DEFINE add(a: int, b: int) -> int
    RETURN a + b
END FUNCTION

SET total TO CALL add WITH 2 AND 3
PRINT "Total: " + total
```

## Variables

```babel
SET name TO "Ada"
SET count TO 3
SET ready TO TRUE
ADD 1 TO count
```

## Functions

```babel
DEFINE greet(name: string) -> void
    PRINT "Hello, " + name
END FUNCTION

CALL greet WITH "Babel"
SET message TO CALL make_message WITH "Babel"
```

## Conditions

Use `=`, `AND`, `OR`, and `NOT` in Babel. The compiler rewrites them for each target language.

```babel
IF score >= 90
    PRINT "A"
ELSE IF score >= 80
    PRINT "B"
ELSE
    PRINT "Keep going"
END IF
```

## Loops

```babel
SET i TO 0
WHILE i < 3
    PRINT i
    ADD 1 TO i
END WHILE

FOR n IN RANGE 1 TO 5
    IF n = 2
        CONTINUE
    END IF
    IF n = 5
        BREAK
    END IF
    PRINT n
END FOR
```

`RANGE start TO end STEP n` is inclusive. `STEP` is optional and defaults to `1`.

## Lists

```babel
SET numbers TO [1, 2, 3]
APPEND 4 TO numbers
SET numbers[1] TO 20

PRINT numbers
PRINT numbers[0]
PRINT LENGTH OF numbers
```

Current list compilation is strongest for numeric lists across Python, JavaScript, and Java.

## Current Targets

- `python`
- `js`
- `ts`
- `java`
- `rust`
- `c`
- `cpp`

Run from the command line:

```bash
python babel_interpreter.py test.bbl python
python babel_interpreter.py test.bbl js
python babel_interpreter.py test.bbl ts
python babel_interpreter.py test.bbl java
python babel_interpreter.py test.bbl rust
python babel_interpreter.py test.bbl c
python babel_interpreter.py test.bbl cpp
python babel_interpreter.py test.bbl run
python babel_interpreter.py test.bbl check
```

The C and C++ generators currently focus on numeric/scalar programs and numeric lists. Rust and TypeScript support the same core feature set as JavaScript for the current Babel examples.
