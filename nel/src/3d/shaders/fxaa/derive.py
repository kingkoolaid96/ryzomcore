#!/usr/bin/env python3
"""Reproducible BSD-reference FXAA derivation; no network, SDK or old header input.

The Ryzom header is read only for verification and engine-interface prefixes.
Use --out for generated review artifacts; --cgc optionally verifies real outputs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from shader_tools import tokens, c_strings, function_parts

HERE = Path(__file__).resolve().parent
SH = HERE.parent
ROOT = HERE.parents[4]
REF = HERE / 'reference-FXAA3_11.h'
BASE = json.loads((HERE / 'baseline.json').read_text())
TRACE = []

def preprocess(text, mode):
    defs = ['FXAA_PC=1', 'FXAA_QUALITY__PRESET=12', 'FXAA_GREEN_AS_LUMA=1', 'FXAA_EARLY_EXIT=0']
    if mode == 'glsl':
        defs += ['FXAA_GLSL_130=1']
    else:
        defs += ['FXAA_HLSL_3=1', 'h4tex2Dlod=tex2Dlod', 'half4=float4', 'half3=float3', 'half2=float2', 'half=float']
    p = subprocess.run(['cpp', '-P', '-undef', '-nostdinc', '-x', 'c'] + ['-D' + d for d in defs] + ['-'], input=text, text=True, capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stderr)
    return p.stdout

ATTRIBUTION = '// Ryzom/NeL adaptations: PC preset 12, green-as-luma, tex2D sampling,\n// and the six-argument Cg interface. See fxaa/README.md for derivation.\n// NeL - MMORPG Framework <https://wiki.ryzom.dev/>\n// Copyright (C) 2014-2020  Jan BOON (Kaetemi) <jan.boon@kaetemi.be>\n//\n// This program is free software: you can redistribute it and/or modify\n// it under the terms of the GNU Affero General Public License as\n// published by the Free Software Foundation, either version 3 of the\n// License, or (at your option) any later version.\n//\n// This program is distributed in the hope that it will be useful,\n// but WITHOUT ANY WARRANTY; without even the implied warranty of\n// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the\n// GNU Affero General Public License for more details.\n//\n// You should have received a copy of the GNU Affero General Public License\n// along with this program.  If not, see <http://www.gnu.org/licenses/>.\n\n'

def replace(s, old, new, expected, reason):
    old=' '.join(tokens(old)); new=' '.join(tokens(new))
    count=s.count(old)
    assert count==expected,(reason,expected,count,old)
    TRACE.append({'reason':reason,'old':old,'new':new,'occurrences':count})
    return s.replace(old,new)

def inline_luma(s):
    ts=tokens(s); count=0
    while 'FxaaLuma' in ts:
        i=ts.index('FxaaLuma'); assert ts[i+1]=='('
        j=i+2; depth=1
        while depth:
            if ts[j]=='(': depth+=1
            if ts[j]==')': depth-=1
            j+=1
        ts[i:j]=ts[i+2:j-1]+['.','y']; count+=1
    assert count==16,count
    TRACE.append({'reason':'Inline FxaaLuma(vec4 rgba) { return rgba.y; }','occurrences':count})
    return ' '.join(ts)

def derive_glsl():
    _,body=function_parts(preprocess(REF.read_text(), 'glsl'),'FxaaPixelShader')
    s=' '.join(body)
    s=replace(s,'vec2 posM; posM.x=pos.x; posM.y=pos.y;','vec2 posM=texCoord0.xy;',1,'Bind fragment input and vectorize independent xy copies')
    s=replace(s,'rgbyM.y','lumaM',11,'Name the immutable green-channel luminance')
    s=replace(s,'vec4 rgbyM=textureLod(tex,posM,0.0);','vec4 rgbyM=textureLod(tex,posM,0.0); float lumaM=rgbyM.y;',1,'Declare lumaM immediately after the center sample')
    s=inline_luma(s)
    s=' '.join('sampler0' if t=='tex' else t for t in tokens(s))
    TRACE.append({'reason':'Bind tex parameter to Ryzom sampler0','kind':'identifier rename'})
    for p in ['posN','posP']:
        s=replace(s,p+'.xy',p,3,'Drop identity xy swizzle on vec2 '+p)
    s=replace(s,'bool earlyExit=range<rangeMaxClamped; if(earlyExit) return rgbyM;','if(range<rangeMaxClamped) { fragColor=rgbyM; return; }',1,'Inline predicate and route early function return to fragment output')
    s=replace(s,'vec2 posB; posB.x=posM.x; posB.y=posM.y;','vec2 posB=posM;',1,'Vectorize independent posB xy copy')
    for p,op in [('posN','-'),('posP','+')]:
        s=replace(s,f'vec2 {p}; {p}.x=posB.x{op}offNP.x*1.0; {p}.y=posB.y{op}offNP.y*1.0;',f'vec2 {p}=posB{op}offNP*1.0;',1,'Vectorize independent initial '+p+' xy arithmetic')
    s=replace(s,'gradient * 1.0 / 4.0','gradient * 0.25',1,'Fold exact power-of-two scalar factor')
    for val in ['1.5','2.0','4.0','12.0']:
        for p,d,op in [('posN','doneN','-='),('posP','doneP','+=')]:
            s=replace(s,f'if(!{d}) {p}.x{op}offNP.x*{val}; if(!{d}) {p}.y{op}offNP.y*{val};',f'if(!{d}) {p}{op}offNP*{val};',1,'Vectorize independent conditional '+p+' search step '+val)
    old=' '.join(tokens('doneNP=(!doneN)||(!doneP);'))
    assert s.count(old)==4
    i=s.rindex(old)
    s=s[:i]+s[i+len(old):]
    TRACE.append({'reason':'Remove final dead doneNP assignment; there are no subsequent reads','old':old,'occurrences':1})
    s=replace(s,'float spanLength=(dstP+dstN);','float spanLength=dstP+dstN;',1,'Remove redundant grouping parentheses')
    s=replace(s,'return vec4(textureLod(sampler0,posM,0.0).xyz,lumaM);','fragColor=vec4(textureLod(sampler0,posM,0.0).xyz,lumaM);',1,'Route final function return to fragment output')
    return 'void main ( ) '+s

def derive_cg():
    ref = REF.read_text()
    marker = '/*============================================================================\n                   GREEN AS LUMA OPTION SUPPORT FUNCTION'
    assert ref.count(marker) == 1
    overrides = '#undef FxaaTexTop\n#define FxaaTexTop(t,p) tex2D(t,p)\n#undef FxaaTexOff\n#define FxaaTexOff(t,p,o,r) tex2D(t,p+(o*r))\n'
    expanded = preprocess(ref.replace(marker, overrides + '\n' + marker), 'cg')
    sig, body = function_parts(expanded, 'FxaaPixelShader')
    unused = ['fxaaConsolePosPos', 'fxaaConsole360TexExpBiasNegOne', 'fxaaConsole360TexExpBiasNegTwo', 'fxaaConsoleRcpFrameOpt', 'fxaaConsoleRcpFrameOpt2', 'fxaaConsole360RcpFrameOpt2', 'fxaaConsoleEdgeSharpness', 'fxaaConsoleEdgeThreshold', 'fxaaConsoleEdgeThresholdMin', 'fxaaConsole360ConstDir']
    params = ' '.join(sig[3:-1]).split(' , ')
    assert len(params) == 16
    kept = []
    removed = []
    for p in params:
        name = tokens(p)[-1]
        if name in unused:
            assert name not in body, name
            removed.append(name)
        else:
            kept.append(p)
    assert len(kept) == 6 and set(removed) == set(unused)
    new_sig = tokens('float4 FxaaPixelShader ( ' + ', '.join(kept) + ' )')
    TRACE.append({'reason': 'Cg: remove ten proven-unused console parameters', 'removed': removed})
    TRACE.append({'reason': 'Cg: retain Ryzom tex2D sampling overrides', 'text': overrides})
    result = 'float FxaaLuma(float4 rgba) { return rgba.y; }\n' + ' '.join(new_sig + body)
    return result, len(body)

def format_tokens(ts):
    """Whitespace-only readable layout; never changes shader tokens."""
    lines = []
    line = []
    depth = 0
    def flush():
        if line:
            lines.append('    ' * depth + ' '.join(line))
            line.clear()
    for t in ts:
        if t == '}':
            flush()
            depth -= 1
            line.append(t)
            flush()
        elif t == '{':
            line.append(t)
            flush()
            depth += 1
        elif t == ';':
            line.append(t)
            flush()
        else:
            line.append(t)
    flush()
    assert depth == 0
    return '\n'.join(lines) + '\n'

def verify():
    TRACE.clear()
    assert hashlib.sha256(REF.read_bytes()).hexdigest() == BASE['reference_sha256']
    cg, count = derive_cg()
    assert tokens(cg) == tokens((SH / 'fxaa3_11.h').read_text())
    strings = c_strings((SH.parent / 'fxaa_program.h').read_text())
    glsl = derive_glsl()
    assert tokens(glsl) == tokens(strings['a_fxaaBody'])
    assert strings['a_fxaaBody'] == strings['a_glsl330f'][strings['a_glsl330f'].index('void main()'):]
    return {'cg_body_tokens': count, 'glsl_tokens': len(tokens(glsl)), 'sso_ubo_body_identical': True, 'transformations': list(TRACE)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, help='Directory for generated review evidence')
    parser.add_argument('--cgc', type=Path, help='Private, separately obtained NVIDIA Cg 3.1.0013 compiler')
    args = parser.parse_args()
    if args.cgc and not args.out:
        parser.error('--cgc requires --out')
    result = verify()
    if args.out:
        out = args.out.resolve()
        if out == ROOT or ROOT in out.parents:
            parser.error('--out must be outside the source checkout')
        out.mkdir(parents=True, exist_ok=True)
        notice = (HERE / 'NOTICE-FXAA-BSD3.txt').read_text()
        strings = c_strings((SH.parent / 'fxaa_program.h').read_text())
        glsl = derive_glsl()
        cg, _ = derive_cg()
        generated = notice + ATTRIBUTION + format_tokens(tokens(cg))
        (out / 'fxaa3_11.h').write_text(generated)
        (out / 'fxaa-body.glsl').write_text(notice + format_tokens(tokens(glsl)))
        (out / 'fxaa330.frag').write_text(notice + ATTRIBUTION + strings['a_glsl330f'].split('void main()')[0] + format_tokens(tokens(glsl)))
        (out / 'fxaa300es-ubo-body.frag').write_text(notice + ATTRIBUTION + strings['a_glsl300esf'] + format_tokens(tokens(glsl)))
        if args.cgc:
            cgc = args.cgc.resolve()
            version = subprocess.run([str(cgc), '--version'], text=True, capture_output=True, check=True)
            version_text = version.stdout + version.stderr
            assert '3.1.0013' in version_text, version_text
            logs = version_text
            result['compiler_version'] = version_text.strip()
            result['compiler_sha256'] = hashlib.sha256(cgc.read_bytes()).hexdigest()
            result['compiled'] = {}
            # Compile the actual checked-out header via its unchanged entrypoint.
            for name, profile, comment in [('a_arbfp1', 'arbfp1', '#'), ('a_ps_2_0', 'ps_2_x', '//')]:
                output = out / (profile + '.txt')
                command = [str(cgc), '-entry', 'fxaa_pp', 'fxaa_pp.cg', '-profile', profile, '-O3', '-fastmath', '-fastprecision', '-o', str(output)]
                p = subprocess.run(command, cwd=SH, text=True, capture_output=True)
                logs += '$ ' + ' '.join(command) + '\n' + p.stdout + p.stderr
                (out / 'compiler.log').write_text(logs)
                assert p.returncode == 0, p.stdout + p.stderr
                text = output.read_text()
                cleaned = '\n'.join(line for line in text.splitlines() if not line.startswith(comment)) + '\n'
                if profile == 'arbfp1':
                    cleaned = cleaned.replace('program.local', 'program.env')
                assert cleaned == strings[name], name
                (out / (name + '-payload.txt')).write_text(cleaned)
                result['compiled'][name] = {'bytes': len(cleaned.encode()), 'byte_identical': True, 'tokens': len(tokens(cleaned))}
        (out / 'verification.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
