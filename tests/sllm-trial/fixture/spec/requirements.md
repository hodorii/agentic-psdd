# Requirements - textkit

## Definition
A small Python library of six text and list helpers for scripts that clean and encode data.

## Scope
- **In scope**: six pure functions

## Requirements

### 1. slugify
- 1.1: [text with letters] returns lowercase words joined by single hyphens
- 1.2: [text with leading or trailing separators] returns no leading or trailing hyphen
- 1.3: [text without any letter or digit] returns an empty string

### 2. parse_duration
- 2.1: [text of number and unit pairs h, m, s] returns the total in seconds
- 2.2: [text with an unknown unit or no pair] raises ValueError

### 3. to_roman
- 3.1: [number from 1 to 3999] returns the Roman numeral in subtractive notation
- 3.2: [number outside 1..3999] raises ValueError

### 4. rle_encode
- 4.1: [text with runs] returns count and character per run
- 4.2: [empty text] returns empty text

### 5. is_balanced
- 5.1: [text with properly nested brackets] returns True
- 5.2: [text with a mismatched or unclosed bracket] returns False

### 6. chunk
- 6.1: [items and a positive size] returns consecutive lists of at most size elements
- 6.2: [size below 1] raises ValueError
