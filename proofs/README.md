# Portable Rattle DSP Proof Collection (`rattle_dsp_proofs`)

This directory is a standalone Bazel module (`module(name = "rattle_dsp_proofs")`) holding reusable, general-purpose Rattle DSP kernels, AnTT specs, and 0-axiom proofs under the [MIT License](../LICENSE). Library-specific proofs stay in each library's fork (`~/code/rattle-scratchpad/<FORK>/rattle_opt/`); general primitives shared across libraries live here.

> **Copyleft boundary:** Never copy code, specs, constants, comments, or test vectors from a GPL, LGPL, AGPL, or MPL repository into `proofs/dsp_core/`. Additions must be cleanroom math / IEEE-754 / permissive work with provenance recorded per [docs/dsp/LICENSING.md](../docs/dsp/LICENSING.md) and [`rattlecage-copyleft`](../skills/rattlecage-copyleft/SKILL.md).

## Packages

| Package | Contents |
|---|---|
| `//dsp_core` | Proved scalar/AVX2/AVX-512 binary32 & binary64 arithmetic, total `f32_to_f64` widening, safe SIMD slice load/store & strided gather helpers (`load/store_{f64x4,f32x8,u32x8,u64x4,u8x16}`, `load_f32x4`, `gather_stride_f32x8`), total `sqrt32_total` & `sqrt64_total`, complex multiply/CMAC/conjugate/magnitude (`cmul_fnmadd32` etc.), unfused & FMA FIR MAC and fused 3D/4D dot (`Dot`, `DotLanes`, `DotAlgebra`, incl. 8-way striped `dot8_*_eq_seq_q`), CSR validity (`Csr`), 30-bit/63-bit 3D Morton Z-order encoding (`Morton`), magic-$2^{52}$ `floor→u32` cell-hash axis binning (`CellHash`: `magic52_64`, `seven64`, `axis_bin`, `real_{zero64,seven64,magic52_64}`, `clamped07_finite_bound`, `add_clamped07_magic52_finite`), GF(2)$^{64}$ jump-ahead `XorShift64*` primitives (`XorShift64`), DF1/DF2/DF2T biquads, radix-2 & radix-4 DFT/DIT/DIF butterflies (`dft4_32`, `butterfly_dit4_fma32`, `dft4_f32x8`, `butterfly_dit4_fma_f32x8`), base-4 digit reversal (`rev4`, `rev4_u32`, `rev4_*`), R2C Hermitian unpack/pack, crossfade, scalar-vector `scale_f32x8` & PCM conversion, executable schedule/bit-reversal/clamp primitives, integer block-quantization distance/summation, 6-bit affine lerp, and 16-bit reciprocal table specs & lemmas (`BlockQuant`, `ExactSmallDiv`), RGBA8/RGB565 & 2-bit DXT1 bit-packing/bit-parallel remap (`BitPack`, `BitPackAlgebra`), power-of-2 bucket snapping & 24-bit signed two's-complement round-trip (`Fixed24`), low-precision float formats (`FloatFormats`: RNE, BF16, FP16, FP8 E4M3/E5M2, MXFP4, R11G11B10F; `Fp16Order`: exact binary16 total-order/radix-key isomorphism), exact 128-bit restoring division, power-of-2 division, ceil-div alignment & Mersenne $2^{31}-1$ mod/rotate (`ExactDiv`), byte-swap, 64-bit bitset / SWAR popcount, tail-masked bitvectors & 3×3 binary-image dilation (`BitOps`), SWAR 4-byte ASCII decimal & RFC 4648 Base64 codec proofs (`SwarCodec`), 4×4 Laplace adjugate/det & symmetric 3×3 adjugate/Cramer/quadric stationarity (`MatrixAlgebra`), 3D tetrahedral/trilinear LUT, 2D separable Catmull–Rom convolution, SPH Poly6/Spiky rational & binary64 bounds, and IEEE-754 `add_comm` & RGB→Hue factoring (`InterpAlgebra`), 2D triangle orient/barycentric/perspective, integer affine block culling, KD-tree hyperplane/box pruning (ℚ & binary32), toroidal wrap bijection & 16×16 Hi-Z tile reductions (`RasterGeom`), binary32/64 rounded square-root monotonicity (`SqrtMono`, `SqrtMono32`), sorting/heap/permutation uniqueness, swap/frame lemmas, ordered-table first-match, 8-bit radix digit histograms & cyclic linear-probing pigeonhole termination (`SortSearch`), 1D weighted SSE Quadrangle Inequality & Divide-and-Conquer DP monotonicity (`QuadrangleDp`), 2D/3D row-major linearization (`GridIndex`), IEEE-754 robust min/max, non-negative absmax monoid & 3D AABB/SAH geometry (`Geom`, `FloatMinMax`, `GeometryBounds`), canonicalization (`Canon`), SIMD lane extraction & reflective/pairwise reduction helpers (`SimdLanes`, `SimdLanes64`, `IntSimdLanes`, `ComplexLanes`, `BiquadLanes`, `DotLanes`), exact algebra (`ComplexAlgebra` incl. `givens_norm_preserve_q` & 4/8-way complex conjugate-toggle dot, `WignerSh`, `BiquadAlgebra`, `DotAlgebra`, `FftAlgebra`, `R2cFftAlgebra`, `ScheduleAlgebra`, `WaitFreeSlotAlgebra`, `CrossfadeAlgebra`, `PcmConvertAlgebra`, `ExpAlgebra`, `HypotAlgebra`), ℤ → ℚ ring embedding (`ZRing`), and the format-generic Regime C forward-error toolkit (`Near`, `Estimate`, `ErrorFloats`, `ErrorLinear`, `ErrorReals`, `ErrorExamples`). See [docs/dsp/DSP_CORE.md](../docs/dsp/DSP_CORE.md). |
| `//math_f64` | Proved binary64 AVX2+FMA SIMD transcendentals (`exp`, branchless monotonic `tanh`, overflow-safe `hypot`, `log`) with 0-ULP scalar ≡ `f64x4` parity, exporting scalar, `f64x4` core, scalar-batch, and 16-wide floor-batch entrypoints (`{exp,tanh,hypot,log}_f64_*`), deduplicated against `//dsp_core` (promoted from Kokkos, `Apache-2.0 WITH LLVM-exception`). |
| `//math_f32/*` | Proved binary32 AVX2+FMA SIMD transcendentals with 0-ULP scalar ≡ `f32x8` parity: `sleef_base` & `sleef_opt` (`sinf_u35`, `cosf_u35`, `expf_u10`, `logf_u35`, `atanf_u35`, `cbrtf_u35`, `hypotf_u35`, promoted from SLEEF, `BSL-1.0`), plus `exp_tanh`, `hypot_log`, and `floor` (`exp`, branchless monotonic `tanh`, overflow-safe `hypot`, `log` scalar, `f32x8`, and floor-batch entrypoints, promoted from Kokkos, `Apache-2.0 WITH LLVM-exception`). |
| `//fixed_q16/*` | Proved Q16.16 fixed-point arithmetic and transcendentals (`base` & `opt`: `sadd`, `ssub`, `mul`, `div`, `sdiv`, `lerp16`, `sqrt`, `sin`, `cos`, `atan2`, `exp`, `log`, scalar + `i32x8` AVX2 batch with `FixmathTheorems.antt`, promoted from `libfixmath`, `MIT`) and branchless CORDIC `asin` sign-select equivalence (`cordic_asin`, promoted from `cordic`, `BSD-3-Clause`). |
| `//fixed_q31/*` | Proved Q31 fixed-point trig, circular/hyperbolic CORDIC, and integer DSP primitives (`base` & `opt`: `cossin`, `atan2`, `cordic_cos_sin`, `cordic_sqrt_atan2`, `cordic_sqrt_atanh2`, branchless `i32x8` CORDIC steps, `IdspTheorems.antt`, promoted from `idsp`, `MIT OR Apache-2.0`). |
| `//scan_rng/*` | Proved u64 parallel reductions, inclusive/exclusive prefix scans, and batched `XorShift64*` PRNGs (`base` & `floor`: `reduce_sum_u64`, `inscan_u64`, `exscan_u64`, `xorshift64_batch`, promoted from Kokkos, `Apache-2.0 WITH LLVM-exception`). |
| `//complex_simd/*` | Proved batched binary32/binary64 AVX2 complex multiply, conjugate multiply, CMAC, and fused magnitude kernels (`base` & `floor`, promoted from Kokkos, `Apache-2.0 WITH LLVM-exception`). |
| `//spatial_hpc/*` | Proved spatial indexing & neighbor-search batch kernels: `arborx` (`morton32/64_batch`, AABB `point_box_dist_f32`, from ArborX, `BSD-3-Clause`) and `cabana` (`cell_hash_3d_batch`, `aosoa_pack8_batch`, `verlet_dist2_mask`, from Cabana, `BSD-3-Clause`). |
| `//linalg_hpc/*` | Proved permissive HPC linear algebra, solver, and stencil kernels: `kk_kernels` (`spmv_csr_f64`, `batched_gemm_8x8_f64`, `blas_dot/axpby_f64`, Kokkos Kernels, `Apache-2.0 WITH LLVM-exception`), `ekat` (Thomas `tridiag_f64_batch`, `pack_scale_add_f64`, `murphy_koop_svp_f64`, EKAT, `BSL-1.0`), `sundials` (`wrms_norm_f64`, `min_quotient_f64`, `constr_mask_f64`, SUNDIALS, `BSD-3-Clause`), `dealii` (`sadd_dot_f64`, `tp_1d/3d_q4`, deal.II, `Apache-2.0 WITH LLVM-exception`), `mfem` (`vec_axpy/dot_f64`, `pa_mass/diffusion_3d_q4`, MFEM, `BSD-3-Clause`), `parthenon` (`plm_van_leer`, `restrict_avg_3d`, `hll_flux_mass`, Parthenon, `BSD-3-Clause`), and `athenak` (`wenoz5`, `mhd_ct_2d`, `mhd_fast_speed`, AthenaK, `BSD-3-Clause`). |
| `//gpu_kernels/*` | Proved permissive GPU/SIMD math & texture/DSP library kernels: `directxmath/{base,opt}` (XDSP `FFT4`, `FFT8`, `FFT16`, full power-of-2 `FFT`, 4×4 block-transpose `FFTUnswizzle`, unfused & FMA `FFTPolar`, and SHMath `SHAdd`, `SHScale`, `SHDot`, sparse Givens `SHRotateZ`, promoted from `microsoft/DirectXMath`, `MIT`, deduplicated against `//dsp_core`), `bc7enc_rdo/{base,opt}` (Regime A exact integer BC4 HQ & BC1 4-color/3-color/fast4 block error & selector search scalar + 16-lane `u8x16`/`u16x16`/`u32x16`/`i32x16` SIMD kernels, promoted from `richgel999/bc7enc_rdo` `rgbcx`, `MIT OR Unlicense`, deduplicated against `//dsp_core`), `rusty_dds/{base,opt}` (Regime A exact 3D 2×2×2 RGBA8 `u16x16` SIMD box filter `downsample_3d_{base,opt}`, Regime A+B 0-ULP ASTC HDR factored `i32x4`+`f64x4` texel & endpoint error `hdr_texel_err_{base,opt}` / `hdr_texel_err_idx_{base,opt}` / `hdr_endpoint_err_{base,opt}`, and O(1) sentinel-encoded quantization step-level LUT `build_step_luts` / `step_level_{base,opt}`, promoted from `Remade-With-Rust/rusty_dds`, `MIT`, deduplicated against `//dsp_core`), `bvh/{base,opt}` (Regime A exact 32-bit/64-bit 3D Morton encoding delegating to `//spatial_hpc/arborx:arborx_kernels` plus full-width `u32x8`/`u64x4` `bvh_morton{32,64}_full_batch_{base,opt}`, Regime B 0-ULP `f32x8` `bbox_half_area_f32_batch_{base,opt}`, packed `[min, -max]` `pack_bbox_f32x8` / `extend_packed_bbox_f32x8`, `sah_bin_project_f32_batch_{base,opt}`, `sah_eval_splits8_f32_{base,opt}`, `node_intersect_{fast,robust}_f32_batch_{base,opt}`, and `tri_intersect_fma_f32_batch_{base,opt}` reusing `dsp_core::dot3_fma_f32x8`, promoted from `madmann91/bvh`, `MIT`, deduplicated against `//dsp_core`), `etcpak/{base,opt}` (Regime A exact BC4/BC3-alpha `bc4_encode_blocks_{base,opt}` with `u8x16`/`u32x8` + bit-parallel nibble LUT + hierarchical 3-bit packing, BC1/BC3-RGB `bc1_encode_blocks_{base,opt}` with `u32x8` + bit-parallel 32-bit DXT1 remap, zero-division `/7`/`/5` multiply-shift BC4 decoder `bc4_decode_blocks_{base,opt}`, and 2-op `u8x16` saturating-palette ETC1/ETC2 Individual/Differential RGB decoder `etc_rgb_decode_blocks_{base,opt}`, promoted from `wolfpld/etcpak`, `BSD-3-Clause`, deduplicated against `//dsp_core`), `spz/{base,opt}` (Regime A+B 0-LSB / 0-ULP 3D Gaussian Splatting pack/unpack & SH rotation kernels: `pack_{sh,scales,colors,alphas,positions_24,quat_st}_{base,opt}`, `unpack_{positions_24,sh,u8_lut,quat_st}_{base,opt}`, and single-pass RGB Wigner-D $R_x(+\pi/2)$ `rotate_sh_band{2,3}_plus_{base,opt}`, reusing `//dsp_core` and `//math_f32/exp_tanh:kokkos_simd_exp_tanh`, promoted from `nianticlabs/spz`, `MIT`, deduplicated against `//dsp_core`), and `tinybvh/{base,opt}` (Regime B+C 0-ULP binary64 scalar ≡ AVX2 `f64x4` BVH construction kernels: packed `(negMin, bmax)` AABB half surface area `aabb_half_area_batch_{base,opt}` reusing `dsp_core::dot3_fma{64,_f64x4}`, empty-guarded FMA SAH split-plane cost `sah_plane_cost_batch_{base,opt}`, packed AABB union `aabb_union_batch_{base,opt}`, and clamped 8-bin centroid projection `bvh_bin_assign_batch_{base,opt}` reusing `dsp_core::clamp_axis_u32` and `store_u32x8`, promoted from `jbikker/tinybvh`, `MIT`, deduplicated against `//dsp_core`). |

The [reduction, distance, polynomial and ring catalogue](../docs/dsp/DSP_CORE.md#reductions-distances-polynomials-and-rings) covers arbitrary-length SIMD dot products, squared distance, rounded square-root minima, horizontal sums, Estrin evaluation, bulk ring operations and binary64 self-dot. It includes a cross-crate proof example and the assumptions behind the error bounds.

## Test standalone

From `proofs/` (requires x86-64 Linux with AVX2 and a built `../rattle/build/rattle`, see [building the toolchain](../README.md#building-the-toolchain)):

```sh
cd proofs
bazel test --disk_cache="${RATTLE_BAZEL_DISK_CACHE:-$HOME/.cache/rattle-bazel-disk-cache}" //dsp_core/... //math_f64/...
```

## Consume from an external fork

In `<FORK>/rattle_opt/MODULE.bazel`:

```starlark
bazel_dep(name = "rattle")
bazel_dep(name = "rattle_dsp_proofs")
```

Point Bazel at your local `rattlecage` checkout via `local_path_override` or CLI flags:

```sh
bazel test \
  --disk_cache="$HOME/.cache/rattle-bazel-disk-cache" \
  --override_module=rattle="$RATTLE_DSP/rattle" \
  --override_module=rattle_dsp_proofs="$RATTLE_DSP/proofs" \
  @rattle_dsp_proofs//dsp_core:dsp_core_test //...
```

In `<FORK>/rattle_opt/<crate>/BUILD.bazel`:

```starlark
rattle_library(
    name = "my_opt",
    deps = [
        "@rattle_dsp_proofs//dsp_core",
        "@rattle//library/std",
    ],
)
```

Rattle source (`use dsp_core::{...};`) and AnTT imports (`from Rattle.dsp_core.specs...`) stay identical across repos.
