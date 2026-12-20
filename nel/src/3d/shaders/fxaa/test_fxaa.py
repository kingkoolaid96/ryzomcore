#!/usr/bin/env python3
"""Focused FXAA source-release regressions (Python standard library + GNU cpp)."""
import hashlib
import json
from pathlib import Path
import unittest
from shader_tools import tokens, c_strings

HERE = Path(__file__).resolve().parent
SHADERS = HERE.parent
ROOT = HERE.parents[4]
BASE = json.loads((HERE / 'baseline.json').read_text())

def sha(data):
    return hashlib.sha256(data).hexdigest()

class FxaaReleaseTests(unittest.TestCase):
    def test_source_is_only_bsd_derived_six_argument_pc_shader(self):
        source = (SHADERS / 'fxaa3_11.h').read_text()
        self.assertIn('Redistribution and use in source and binary forms', source)
        self.assertIn('Ryzom', source)
        self.assertIn('GNU Affero General Public License', source)
        self.assertEqual(sha(' '.join(tokens(source)).encode()), BASE['source_tokens_sha256'])
        self.assertEqual(len(tokens(source)), BASE['source_token_count'])
        self.assertNotIn('#if', source)

    def test_only_registered_payloads_remain_byte_exact(self):
        strings = c_strings((ROOT / 'nel/src/3d/fxaa_program.h').read_text())
        self.assertEqual(set(strings), set(BASE['payloads']))
        for name, expected in BASE['payloads'].items():
            with self.subTest(name=name):
                self.assertEqual(sha(strings[name].encode()), expected['sha256'])
                self.assertEqual(len(strings[name].encode()), expected['bytes'])
                self.assertEqual(len(tokens(strings[name])), expected['tokens'])
        used = set(tokens((ROOT / 'nel/src/3d/fxaa.cpp').read_text())) & set(strings)
        self.assertEqual(used, set(BASE['payloads']))

    def test_reference_derivation_and_notices_are_self_contained(self):
        reference = HERE / 'reference-FXAA3_11.h'
        self.assertTrue(reference.is_file(), 'Missing pinned BSD reference')
        self.assertEqual(sha(reference.read_bytes()), BASE['reference_sha256'])
        notice = (HERE / 'NOTICE-FXAA-BSD3.txt').read_bytes()
        self.assertEqual(notice, b'\n'.join(reference.read_bytes().splitlines()[:33]) + b'\n')
        self.assertTrue((SHADERS / 'fxaa3_11.h').read_bytes().startswith(notice))
        self.assertNotIn('FXAA is in public domain', (SHADERS / 'readme.txt').read_text())
        self.assertTrue((HERE / 'README.md').is_file())
        import derive
        result = derive.verify()
        self.assertEqual(result['cg_body_tokens'], 1733)
        self.assertEqual(result['glsl_tokens'], 1449)
        self.assertTrue(result['sso_ubo_body_identical'])

    def test_source_snapshot_gate_rejects_old_header_and_unused_definitions(self):
        import shader_tools
        checker = getattr(shader_tools, 'snapshot_problems', None)
        self.assertTrue(callable(checker), 'Missing source-snapshot release gate')
        assert checker is not None
        # The control contains only an identifying notice, never the old full source.
        old_notice = ('COPYRIGHT (C) 2010, 2011 NVIDIA ' + 'CORPORATION. ALL RIGHTS RESERVED.').encode()
        self.assertTrue(checker([('renamed-header.h', old_notice)], BASE))
        for name in BASE['unused']:
            self.assertTrue(checker([('new-use.cpp', ('use(' + name + ');').encode())], BASE))
        import os
        def snapshot():
            for directory, dirs, names in os.walk(ROOT):
                dirs[:] = [d for d in dirs if d not in ('.git', '__pycache__')]
                for name in names:
                    path = Path(directory) / name
                    if path.name == '.git' or path.is_symlink():
                        continue
                    yield path.relative_to(ROOT).as_posix(), path.read_bytes()
        self.assertEqual(checker(snapshot(), BASE), [])

if __name__ == '__main__':
    unittest.main(verbosity=2)
