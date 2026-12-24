"""Parse a MySQL dump's INSERT statements into {table: [row tuples]} and columns from CREATE TABLE."""
import re, sys, json, pickle

ESC = {'0': '\0', 'n': '\n', 'r': '\r', 't': '\t', 'Z': '\x1a', 'b': '\b'}

def parse_values(s, i):
    """Parse '(..),(..);' starting at s[i]; yield tuples."""
    rows, n = [], len(s)
    while i < n:
        while s[i] in ' ,\n\r\t':
            i += 1
        if s[i] == ';':
            return rows, i + 1
        assert s[i] == '(', s[i:i + 50]
        i += 1
        row = []
        while True:
            c = s[i]
            if c == "'":
                i += 1
                buf = []
                while True:
                    c = s[i]
                    if c == '\\':
                        buf.append(ESC.get(s[i + 1], s[i + 1])); i += 2
                    elif c == "'":
                        if s[i + 1] == "'":
                            buf.append("'"); i += 2
                        else:
                            i += 1; break
                    else:
                        j = i
                        while s[j] not in "\\'":
                            j += 1
                        buf.append(s[i:j]); i = j
                row.append(''.join(buf))
            else:
                j = i
                while s[j] not in ',)':
                    j += 1
                tok = s[i:j].strip(); i = j
                row.append(None if tok == 'NULL' else tok)
            if s[i] == ',':
                i += 1
            elif s[i] == ')':
                i += 1; break
        rows.append(tuple(row))
    return rows, i

def load(path):
    s = open(path, encoding='utf-8', errors='replace').read()
    cols = {}
    for m in re.finditer(r"CREATE TABLE `(\w+)` \((.*?)\n\)", s, re.S):
        cols[m.group(1)] = re.findall(r"^\s*`(\w+)`", m.group(2), re.M)
    data = {}
    for m in re.finditer(r"INSERT INTO `(\w+)`(?: \([^)]*\))? VALUES\s", s):
        rows, _ = parse_values(s, m.end())
        data.setdefault(m.group(1), []).extend(rows)
    return cols, data

if __name__ == '__main__':
    cols, data = load(sys.argv[1])
    for t, rows in data.items():
        assert all(len(r) == len(cols[t]) for r in rows), t  # self-check: column count matches
    pickle.dump((cols, data), open(sys.argv[2], 'wb'))
    for t in cols:
        print(t, len(data.get(t, [])))
