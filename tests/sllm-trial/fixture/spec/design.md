# Design - textkit

## Definition
A small Python library of six text and list helpers for scripts that clean and encode data.

## Boundary Commitments

### This spec owns
- **textkit package**: six pure functions, no I/O

### Not owned
- **Callers**: input validation beyond the stated errors

## Architecture

### Key Decisions
- **D1 slugify is a pure function**: no state - reason: easy to test.
- **D2 parse_duration is a pure function**: no state - reason: easy to test.
- **D3 to_roman is a pure function**: no state - reason: easy to test.
- **D4 rle_encode is a pure function**: no state - reason: easy to test.
- **D5 is_balanced is a pure function**: no state - reason: easy to test.
- **D6 chunk is a pure function**: no state - reason: easy to test.

## Components and Interfaces

### textkit/slug.py - slugify
- Intent: Lowercase, replace every run of non-alphanumeric ASCII characters with one hyphen, strip leading and trailing hyphens.
- Requirements: 1.1~1.3
```python
def slugify(text: str) -> str: ...
```

### textkit/duration.py - parse_duration
- Intent: Parse strings made of number+unit pairs (h, m, s) such as "1h30m" and return total seconds; raise ValueError for anything else.
- Requirements: 2.1~2.2
```python
def parse_duration(text: str) -> int: ...
```

### textkit/roman.py - to_roman
- Intent: Convert 1..3999 to a Roman numeral using subtractive notation; raise ValueError outside the range.
- Requirements: 3.1~3.2
```python
def to_roman(number: int) -> str: ...
```

### textkit/rle.py - rle_encode
- Intent: Run-length encode: each run becomes count then character ("aaab" -> "3a1b"); empty text gives empty text.
- Requirements: 4.1~4.2
```python
def rle_encode(text: str) -> str: ...
```

### textkit/brackets.py - is_balanced
- Intent: True when (), [] and {} are properly nested and closed; other characters are ignored.
- Requirements: 5.1~5.2
```python
def is_balanced(text: str) -> bool: ...
```

### textkit/chunks.py - chunk
- Intent: Split items into consecutive lists of at most size elements; raise ValueError when size < 1.
- Requirements: 6.1~6.2
```python
def chunk(items: list, size: int) -> list: ...
```
