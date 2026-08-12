import re

html = open('templates/index.html', encoding='utf-8', errors='ignore').read()
matches = list(re.finditer(r'<script\b[^>]*>(.*?)</script>', html, re.DOTALL))

for b_idx, m in enumerate(matches):
    code = m.group(1)
    stack = []
    in_string = None
    escape = False
    in_comment_inline = False
    in_comment_block = False

    for pos, char in enumerate(code):
        if in_comment_inline:
            if char == '\n':
                in_comment_inline = False
            continue
        if in_comment_block:
            if char == '*' and pos + 1 < len(code) and code[pos+1] == '/':
                in_comment_block = False
            continue
        if escape:
            escape = False
            continue
        if char == '\\':
            escape = True
            continue
        if in_string:
            if char == in_string:
                in_string = None
            continue
        if char in ('"', "'", '`'):
            in_string = char
            continue
        if char == '/' and pos + 1 < len(code):
            if code[pos+1] == '/':
                in_comment_inline = True
                continue
            elif code[pos+1] == '*':
                in_comment_block = True
                continue
        
        line_num = code[:pos].count('\n') + 1
        if char in '{([':
            stack.append((char, line_num, pos))
        elif char in '})]':
            if not stack:
                print(f'Block {b_idx+1} UNMATCHED CLOSING {char} at line {line_num}')
            else:
                top, top_line, top_pos = stack.pop()
                matching = {'}':'{', ')':'(', ']':'['}
                if top != matching[char]:
                    print(f'Block {b_idx+1} MISMATCH: {top} (L{top_line}) vs {char} (L{line_num})')

    if stack:
        print(f'Block {b_idx+1} UNCLOSED TOKENS ({len(stack)}):')
        for tok, line_num, pos in stack:
            snippet = code[pos:pos+40].replace('\n', ' ')
            print(f'  {tok} at line {line_num}: {snippet}')
    else:
        print(f'Block {b_idx+1} OK!')
