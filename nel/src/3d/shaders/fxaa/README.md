# FXAA PC source and reproducible derivation

## Scope and notices

`../fxaa3_11.h` is now **only the six-argument PC Cg shader**, fixed at quality
preset 12 and green-as-luma. It replaces, rather than relicenses, the historical
2010/2011 header. No old full-header copy is part of this source snapshot.
The former console/experimental embedded definitions were unused and removed;
all eight registered component strings (four pixel variants and three vertex
wrappers) remain byte-identical to base commit
`ae413b45838e9ac103f04e1c5eec429855d1f57c`.

The NVIDIA notice in `NOTICE-FXAA-BSD3.txt` is copied verbatim from the first
33 lines of `reference-FXAA3_11.h` and retained in the new source. Binary release
documentation/materials must include this complete notice. The NVIDIA algorithm
is BSD-3-Clause; the Ryzom/NeL interfaces and adaptations retain their existing
AGPL-3.0-or-later obligations and authors' rights. See the repository `LICENSE`
and Jan BOON's copyright and license in `../../fxaa.cpp`. This is technical
provenance, **not legal approval** or a new grant for the removed historical file.

## Pinned, human-readable reference

`reference-FXAA3_11.h` is an unmodified, locally retained reference:

- URL: https://raw.githubusercontent.com/hghdev/NVIDIAGameWorks-GraphicsSamples/76fd049ed388628dfbf525397632c901fb925e30/samples/es3-kepler/FXAA/FXAA3_11.h
- SHA-256: `ad82e2c292fa9ad91b8ad89dd5407f626766bcf3647b93556940353524b198c6`
- Its file-specific notice is NVIDIA copyright 2014–2015, BSD-3-Clause.[1]
- The mirror is not independently authenticated as a current NVIDIA-owned
  repository; unsigned import metadata is not proof of historical license
  authority. This replacement relies on the retained file-specific BSD notice,
  not the former unsupported public-domain sentence or the old header's disclaimer.
  The sample collection's general SDK terms were not substituted for that notice;
  any interaction of notices remains a review question.

Additional, bounded public corroboration: Godot maintainer clayjohn's
2024-06-13 comment on PR 89582 confirms that GameWorks SDK 3.00 included FXAA
3.11, identifies the hghdev mirror as the NVIDIA version, and directs retention
of the 2014–2015 NVIDIA BSD-3-Clause attribution.[2] NVIDIA's archived FXAA sample
documentation independently identifies the included `FXAA3_11.h`.[3] NVIDIA's
samples-3.0 announcement links the original `NVIDIAGameWorks/GraphicsSamples`
repository.[4] These corroborate the mirror's lineage, not a retroactive grant
for Ryzom's removed historical header or a blanket legal approval.

The complete reference is preferred human-readable algorithm source; the small
replacement is readable Cg with no inactive console/preset branches. Changes to
the algorithm should be made in the reference or explicitly in `derive.py`'s
checked transformations, then regenerated and reviewed, not patched in assembly.
The reference is not the removed historical Ryzom header.

## Reproduction (offline)

Requirements: Python 3 standard library, GNU `cpp`. From repository root:

```sh
python3 -B nel/src/3d/shaders/fxaa/test_fxaa.py
python3 -B nel/src/3d/shaders/fxaa/derive.py --out /absolute/path/outside-checkout
```

`derive.py` never reads the historical file, Git history, another checkout, or
an external audit directory. It reads the new header only as a comparison target.
It derives the algorithm from the pinned reference and reads current embedded
strings only for comparison and the engine-interface prefixes. The result records
each checked replacement and its exact occurrence count. `baseline.json` fixes
all registered payload bytes/tokens and the minimal source token identity against
the pre-change source and completed reference reconstruction; do not update it
merely to suppress a failing regression. Tests scan the source snapshot to reject
a reintroduced old full header and repository-wide unreferenced-symbol uses.

### Legacy Cg → ARB / D3D

1. Define PC=1, HLSL3=1, preset=12, GREEN_AS_LUMA=1, EARLY_EXIT=0 and the engine's
   half→float aliases. Before `FxaaLuma`, apply the retained Ryzom sampling macros:
   `FxaaTexTop(t,p)=tex2D(t,p)` and `FxaaTexOff(t,p,o,r)=tex2D(t,p+(o*r))`.
2. Preprocess, select `FxaaPixelShader`, and remove exactly ten console-only
   arguments after checking each has no active PC-body use. Retain six arguments,
   `FxaaLuma(rgba)=rgba.y`, and the entire **1,733-token** PC function body.
3. Preserve `../fxaa_pp.cg`'s entrypoint and uniform interface unchanged. The
   compiler is optional/private tooling, **not** redistributed here. With a
   separately obtained NVIDIA Cg 3.1.0013 compiler:

```sh
python3 -B nel/src/3d/shaders/fxaa/derive.py --out /absolute/path/outside-checkout --cgc /absolute/path/to/cgc
```

This compiles the **actual checked-out** `fxaa_pp.cg` including the new header,
with `-entry fxaa_pp -profile arbfp1|ps_2_x -O3 -fastmath -fastprecision`, exactly
the pixel commands in `../compile.bat`. Drop compiler metadata comment lines;
for ARB only translate `program.local` to `program.env` (engine constants).
The executable payloads must match `a_arbfp1` (**6,833 bytes**) and `a_ps_2_0`
(**6,325 bytes**) exactly. The April 2012 Linux compiler (3.1.0013, Apr 24 build)
previously reproduced both Windows Apr 18 build payloads; a C7021 TEX-semantic
warning per profile is expected, not an error. Logs/results go only to `--out`.

### Modern GLSL → UBO / SSO

The same pinned reference is preprocessed with GLSL_130=1, PC=1, preset=12,
GREEN_AS_LUMA=1. Enumerated transformations in `derive_glsl()`:

- Bind fragment coordinates, sampler and quality uniforms to the retained engine
  interface; change function returns to fragment-output writes.
- Inline 16 green-channel `FxaaLuma` calls; name immutable center luma `lumaM`.
- Vectorize independent component copies/search arithmetic and remove identity xy
  swizzles on vec2 values.
- Fold gradient's power-of-two factor to `0.25`; remove redundant parentheses.
- Inline the range early-return predicate; remove only the final dead `doneNP` write.

The generated body must match **all 1,449 executable tokens** in `a_fxaaBody`.
Its original byte representation must equal the `a_glsl330f` body independently.
Generated `fxaa330.frag` retains the SSO prefix; `fxaa300es-ubo-body.frag` retains
the UBO prefix and still requires normal engine-injected UBO declarations.
The actual PC range early return is retained: the old embedded "No Early Exit"
comment and EARLY_EXIT=0 do not remove this PC-branch return.

`gen_embedded.py` is a wind-tree generator, **not** an FXAA generator. Existing
embedded payloads are intentionally not rewritten. Assembly regeneration,
source-token identity and tests do not constitute a GPU rendering test, a native
Windows rebuild, release-notice staging or legal clearance. Those are separate
release review/acceptance steps.

## Sources

[1] https://raw.githubusercontent.com/hghdev/NVIDIAGameWorks-GraphicsSamples/76fd049ed388628dfbf525397632c901fb925e30/samples/es3-kepler/FXAA/FXAA3_11.h
[2] https://github.com/godotengine/godot/pull/89582
[3] https://archive.docs.nvidia.com/gameworks/content/gameworkslibrary/graphicssamples/opengl_samples/fxaa.htm
[4] https://developer.nvidia.com/gameworks-vulkan-and-opengl-samples-30-released
