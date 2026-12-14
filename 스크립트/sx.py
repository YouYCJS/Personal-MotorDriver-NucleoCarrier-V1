# minimal s-expression tools for kicad files
import re
BS = chr(92)

def find_block(s, start):
    depth = 0; i = start; n = len(s); instr = False
    while i < n:
        c = s[i]
        if instr:
            if c == BS:
                i += 2; continue
            if c == '"':
                instr = False
        else:
            if c == '"':
                instr = True
            elif c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0:
                    return i + 1
        i += 1
    raise ValueError('unbalanced')

def top_children(s, head):
    i = s.index('(') + 1; n = len(s); out = []
    instr = False
    while i < n:
        c = s[i]
        if instr:
            if c == BS:
                i += 2; continue
            if c == '"':
                instr = False
        elif c == '"':
            instr = True
        elif c == '(':
            e = find_block(s, i)
            m = re.match(r'\(\s*([^\s()]+)', s[i:i + 60])
            if m and (head is None or m.group(1) == head):
                out.append((i, e))
            i = e; continue
        i += 1
    return out
