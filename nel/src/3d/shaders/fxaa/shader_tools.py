"""Shader token and C literal readers; adapted from the provenance audit."""
import ast
import re

LEX = re.compile('//[^\\n]*|/\\*[\\s\\S]*?\\*/|"(?:\\\\.|[^"\\\\])*"|[A-Za-z_][A-Za-z_0-9]*|(?:[0-9]+\\.[0-9]*|\\.[0-9]+|[0-9]+)(?:[eE][+-]?[0-9]+)?|<<=|>>=|\\+\\+|--|\\+=|-=|\\*=|/=|==|!=|<=|>=|&&|\\|\\||<<|>>|[^\\s]')

def tokens(text):
    return [m.group() for m in LEX.finditer(text) if not m.group().startswith(('//', '/*'))]

def c_strings(text):
    ts = tokens(text)
    found = {}
    for i in range(len(ts)-5):
        if ts[i:i+4] == ['const', 'char', '*', ts[i+3]] and ts[i+4]=='=':
            name=ts[i+3]
            j=i+5
            parts=[]
            while ts[j] != ';':
                assert ts[j].startswith('"'), (name, ts[j])
                parts.append(ast.literal_eval(ts[j])); j+=1
            found[name]=''.join(parts)
    return found

def function_parts(text, name):
    ts = tokens(text)
    at = ts.index(name)
    opening = ts.index('{', at)
    level = 1
    closing = opening + 1
    while level:
        if ts[closing] == '{': level += 1
        if ts[closing] == '}': level -= 1
        closing += 1
    return ts[at-1:opening], ts[opening:closing]

def snapshot_problems(files, baseline):
    """Reject an old full-header copy or any executable use of removed symbols.

    `files` is an iterable of (source-snapshot relative path, bytes). No Git
    history or external checkout is read. Quoted manifest names are not uses.
    """
    import hashlib
    problems = []
    old_notice = b'COPYRIGHT (C) 2010, 2011 NVIDIA ' + b'CORPORATION. ALL RIGHTS RESERVED.'
    unused = set(baseline['unused'])
    identifiers = re.compile(rb'\b(?:' + b'|'.join(n.encode() for n in sorted(unused)) + rb')\b')
    for name, data in files:
        if hashlib.sha256(data).hexdigest() == baseline['old_header_sha256'] or old_notice in data:
            problems.append(name + ': historical ambiguous FXAA header')
        if identifiers.search(data):
            hits = unused & set(tokens(data.decode('utf-8', errors='replace')))
            if hits:
                problems.append(name + ': removed FXAA identifiers: ' + ', '.join(sorted(hits)))
    return problems
