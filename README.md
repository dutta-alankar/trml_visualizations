# TRML visualizations for talks

Slices and 3D volume renderings of the 332 double-anchored, no-floor TRML runs
(`no_thermostat_double_anchor_no_floor`) listed in `../trml_analysis_runs.md`.
They show temperature, pressure, the passive scalar, the shear velocity v_x/c_s,hot and the
cooling emissivity, with streamlines of the flow on the velocity slices and as tubes in every 3D
rendering.
Every image and movie comes in a **dark** and a **light** theme (`*_dark.*`, `*_light.*`).
No image or movie carries explanatory notes: they show only titles, the runs' parameters, field
names, panel labels, axes, colour bars and the time. What each panel shows and how it is measured
is described here.
Open `index.html` in a browser to browse everything. Its theme buttons switch the variants.
**Web page with the movies playing:** https://dutta-alankar.github.io/trml_visualizations/

This repository holds the code and a few [examples](#examples); the full set of outputs (about 16 GB) is made by running the scripts (see *Running the scripts*).

Every movie opens on a **title card**: a banner spanning the whole frame, with
"Turbulent Radiative Mixing Layer" and the simulation parameters at its centre, for
0.8 s; in the next 0.5 s the banner fades and the first frame comes into focus, and the
run plays from there. Inside the movie the only text at the top is the time, at the centre. Movies play
at **half** the pace of the first version (10 t_cc in 27 s), and each has a **zoom**
variant (`*_zoom_<theme>.mp4`) over (z − z_mid)/L ∈ [−1.8, 1].

## Examples

A few of the movies are in [`examples/`](examples). The animations below are previews (the whole movie, sped up and at reduced size); follow the links for the full-resolution MP4s (1920×1080, 30 fps). Each preview follows your browser's colour scheme: dark theme in dark mode, light theme in light mode.

### Two Damköhler numbers in 3D

Da = 14.65 (left) and 1465 (right), κ = 0, N = 256: temperature volume renderings with the streamline tubes, the camera moving as the layers evolve. At t = 2, 5 and 10 t_cc the movie pauses, cycles through pressure, the passive scalar, v_x/c_s,hot and the cooling emissivity, then plays on. All fields share one colour range across the two boxes.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/previews/3d_pair_da_k0_N256_cycle_T_dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="examples/previews/3d_pair_da_k0_N256_cycle_T_light.webp">
  <img alt="Two Damköhler numbers in 3D" src="examples/previews/3d_pair_da_k0_N256_cycle_T_light.webp" width="640">
</picture>

Full movie: [dark theme](examples/3d_pair_da_k0_N256_cycle_T_dark.mp4) · [light theme](examples/3d_pair_da_k0_N256_cycle_T_light.mp4) (preview 5× faster than the movie).

### One run in 3D

κ = 0, Da = 1465, N = 256: the same choreography for a single box.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/previews/3d_single_k0_Da1465_N256_cycle_T_dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="examples/previews/3d_single_k0_Da1465_N256_cycle_T_light.webp">
  <img alt="One run in 3D" src="examples/previews/3d_single_k0_Da1465_N256_cycle_T_light.webp" width="640">
</picture>

Full movie: [dark theme](examples/3d_single_k0_Da1465_N256_cycle_T_dark.mp4) · [light theme](examples/3d_single_k0_Da1465_N256_cycle_T_light.mp4) (preview 5× faster than the movie).

### Slices of one run

κ = 0, Da = 1465, N = 256: x–z slices at y = L/2 of the five fields over (z − z_mid)/L ∈ [−1.8, 1], z up, with streamlines of (v_x, v_z) on the velocity slice.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/previews/slices_k0_Da1465_N256_zoom_dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="examples/previews/slices_k0_Da1465_N256_zoom_light.webp">
  <img alt="Slices of one run" src="examples/previews/slices_k0_Da1465_N256_zoom_light.webp" width="640">
</picture>

Full movie: [dark theme](examples/slices_k0_Da1465_N256_zoom_dark.mp4) · [light theme](examples/slices_k0_Da1465_N256_zoom_light.mp4) (preview 2× faster than the movie).

### A scan in Da

Temperature slices of eight runs at κ = 5.411 κ_Sp, N = 40, Da = 0.1465 to 7.3×10⁵, side by side.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/previews/compare_da_k5.411_T_zoom_dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="examples/previews/compare_da_k5.411_T_zoom_light.webp">
  <img alt="A scan in Da" src="examples/previews/compare_da_k5.411_T_zoom_light.webp" width="640">
</picture>

Full movie: [dark theme](examples/compare_da_k5.411_T_zoom_dark.mp4) · [light theme](examples/compare_da_k5.411_T_zoom_light.mp4) (preview 2× faster than the movie).

### A scan in conduction at Da = 1465

Temperature slices of six runs at Da = 1465, N = 40: κ/κ_Sp = 0, 0.054, 0.3, 2.16, 10.8 and 32.5.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/previews/compare_kappa_Da1465_T_zoom_dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="examples/previews/compare_kappa_Da1465_T_zoom_light.webp">
  <img alt="A scan in conduction at Da = 1465" src="examples/previews/compare_kappa_Da1465_T_zoom_light.webp" width="640">
</picture>

Full movie: [dark theme](examples/compare_kappa_Da1465_T_zoom_dark.mp4) · [light theme](examples/compare_kappa_Da1465_T_zoom_light.mp4) (preview 2× faster than the movie).

### A scan in conduction at Da = 14.65

The same six conductivities at Da = 14.65.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="examples/previews/compare_kappa_Da14.65_T_zoom_dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="examples/previews/compare_kappa_Da14.65_T_zoom_light.webp">
  <img alt="A scan in conduction at Da = 14.65" src="examples/previews/compare_kappa_Da14.65_T_zoom_light.webp" width="640">
</picture>

Full movie: [dark theme](examples/compare_kappa_Da14.65_T_zoom_dark.mp4) · [light theme](examples/compare_kappa_Da14.65_T_zoom_light.mp4) (preview 2× faster than the movie).

The MP4s in `examples/` are the production files, unchanged, stored with [Git LFS](https://git-lfs.com) (run `git lfs install` before cloning to get them; without it they arrive as small pointer files). The previews are ordinary files. `python make_examples.py` remakes the folder from a production run.

## Highlights for a talk

- **Resolution, side by side:** `movies3d/pairs/res_k0_Da1465/res_k0_Da1465_cycle_T_dark.mp4`
  (N = 40 vs 256 at Da = 1465: the same layer, smooth sheets vs fine turbulent structure), and the
  same at Da = 14.65 (`res_k0_Da14.65`).
- **Damköhler number at N = 256:** `movies3d/pairs/da_k0_N256/da_k0_N256_cycle_T_dark.mp4`; at N = 40
  over five decades, `da_k0_N40_wide`.
- **One run, close up:** `movies3d/single/k0_Da1465_N256/k0_Da1465_N256_solo_T_zoom_dark.mp4` and its
  `fields_zoom` (the five fields at once).
- **The flow:** `movies3d/pairs/da_k0_N40/da_k0_N40_cycle_vx_dark.mp4`: v_x/c_s,hot with the
  streamline tubes, the hot gas streaming down into the layer and turning with it.
- **Conduction:** `movies3d/pairs/kappa_Da1465_N80/` (κ = 0 vs 10.8 κ_Sp), and the six-κ slice gallery
  `compare/kappa/kappa_Da1465/slices_edot_zoom_dark.mp4`.
- **Slices of a run:** `runs/resolution/k0_Da1465_N256_M0.665/slices_zoom_dark.mp4` (the five fields
  over the layer, z up, streamlines on the velocity).
- **A scan at a glance:** `compare/da/da_k0/slices_T_dark.mp4` (eight Da side by side), and the still
  `compare/da/da_k0/vol_edot_dark.png`: the emissivity of the eight runs on one scale, from a faint haze
  at Da = 0.15 to bright filaments at Da = 7×10⁵.

Every file has a `_light` twin for a light slide background.

## What is where

| path | what |
|---|---|
| `runs/<group>/<tag>/` | per run, for all 332 runs (see below) |
| `compare/<da\|kappa\|shear\|resolution>/<set>/` | runs differing in one parameter, side by side |
| `movies3d/pairs/<name>/` | 3D movies of two runs side by side |
| `movies3d/single/<name>/` | 3D movies of one run |
| `examples/`, `examples/previews/` | the movies shown in *Examples* (Git LFS), and their animated previews (`make_examples.py`) |
| `index.html`, `thumbs/` | contact sheet of a production (`python make_index.py` makes it; not in the repository) |
| `logs/`, `logs/slurm/` | logs of the production runs (driver logs; one file per slurm array task) |
| `slurm/` | the job scripts that make everything on the cluster (see *On the cluster*) |
| `fonts/` | Open Sans, bundled for the compute nodes |
| `LICENSE` | the MIT License of the code here |
| `requirements.txt` | the Python packages the scripts import, at the tested versions (see *Running the scripts*) |
| `cache/` | z_mid tracks per run (`<tag>_zmid.npz`) |

`<group>` is `da-scans/kappa_<κ/κ_Sp>`, `resolution` or `shear`. `<tag>` is
`k<κ/κ_Sp>_Da<Da>_N<N>_M<shear Mach>`, e.g. `k0_Da1465_N256_M0.665`.

### Per run (`runs/.../<tag>/`)

| file | content |
|---|---|
| `slice_<theme>.png` | the five fields in the x–z plane at y = L/2, t = 10 t_cc, (z − z_mid)/L ∈ [−3.5, 3.5]; streamlines on the velocity |
| `slices_timeseries_<theme>.png` | the same at t/t_cc = 0.5, 1, 2, 4, 7, 10 (rows) |
| `slices_<theme>.mp4` | the slice slide over the whole run, z across, (z − z_mid)/L ∈ [−3.5, 3.5] (31 s) |
| `slices_zoom_<theme>.mp4` | its zoom: the five fields side by side as columns, z up (hot on top), (z − z_mid)/L ∈ [−1.8, 1] |
| `vol_fields_<theme>.png` | the five fields in 3D, stacked as on the slice slide: one strip per field, the box over (z − z_mid)/L ∈ [−3.5, 3.5] lying along z, nearly side-on, one camera for all |
| `vol_<look>_<theme>.png` | one look full frame: `T`, `P`, `tracer` (the passive scalar), `vx` (the velocity), `edot` (from the hot side), `glow` (from the cold side) |
| `vol_timeseries_<T\|edot>_<theme>.png` | one look at the six times, one camera |
| `meta.json` | run path, dumps used, t/t_cc, z_mid, the ε scale |

### Comparisons (`compare/<group>/<set>/`)

- `da/da_k<κ>`: Da = 0.15 … 7.3×10⁵ (8 values) at each of the 10 κ, N = 40.
- `kappa/kappa_Da<Da>`: κ/κ_Sp = 0 … 32 (6 values) at Da = 14.6, 1465, 1.5×10⁴, 1.5×10⁵.
- `kappa/kappa_Da1.465e4_M0.248`: the κ scan of the shear runs at 𝓜 = 0.248.
- `shear/shear_Da<Da>`: shear Mach 0.067 … 0.92 at five Da, κ = 0.
- `resolution/res_k<κ>_Da<Da>`: the resolution ladders, N = 40 … 256.

Each set contains:
- `slices_<field>_<theme>.png`: the slices side by side, z up, t = 10 t_cc (`<field>`: `T`, `P`,
  `tracer`, `vx`, `edot`; streamlines on `vx`).
- `vol_<look>_<theme>.png`: the boxes standing side by side, with one camera for all.
- `slices_<field>_<theme>.mp4`: the slices side by side over the whole run, (z − z_mid)/L ∈ [−2.5, 1.5].
- `slices_<field>_zoom_<theme>.mp4`: the same over [−1.8, 1]. The columns grow where their height
  limits them (up to six runs); the eight-run Da sets are limited by the frame's width, so their zoom
  is a crop at the same scale.

### 3D movies (`movies3d/`)

| file | content |
|---|---|
| `<name>_cycle_<field>_<theme>.mp4` | `<field>` is the primary field; the run plays while the camera moves and zooms. At t = 2, 5 and 10 t_cc it **pauses**: the frame cross-fades through the other four fields, each with its own camera move away from the paused pose and back. It then returns to the primary field and **resumes**. |
| `<name>_solo_<field>_<theme>.mp4` | one field throughout, the camera moving and zooming as the run evolves; ends with a look around the last snapshot |
| `<name>_fields_<theme>.mp4` | (single runs) the five fields, three over two, under one moving camera |
| `<name>_<kind>[_<field>]_zoom_<theme>.mp4` | (single runs) the zoom variant of each: the box cut to (z − z_mid)/L ∈ [−1.8, 1] |

Lengths: solo and fields 32 s, cycle 75 s, all with the 1.3 s title card. Every 3D movie and still
carries the streamline tubes (see *Streamlines*). The colour bar is long and
bold along the bottom, one under both boxes of a pair (the boxes share every field's scale, the
emissivity's included); a pair's boxes carry their labels on top.

The full movies show the box over (z − z_mid)/L ∈ [−2.2, 1.6] for a single run and [−1.4, 1.1]
for a pair (standing boxes). The zoom window [−1.8, 1] brings a single run's box 1.36× closer. The
pairs have no zoom variant: their boxes already show less than that window, and a [−1.8, 1] box
would have to be drawn smaller to fit under the labels (`make_movies3d.py --only <pair> --zoom`
still makes one).

Pairs (`python make_movies3d.py --list`):
- `da_k0_N40`: Da 14.65 vs 1465.
- `da_k0_N40_wide`: Da 1.465 vs 1.465×10⁵.
- `da_k0_N256`: Da 14.65 vs 1465, N = 256.
- `res_k0_Da1465`: N = 40 vs N = 256.
- `res_k0_Da14.65`: N = 40 vs N = 256.
- `kappa_Da1465_N80`: κ = 0 vs 10.8 κ_Sp.
- `kappa_Da1.465e4_N40`: κ = 0 vs 32.5 κ_Sp.
- `shear_k0_Da1465_N40`: 𝓜 = 0.0665 vs 0.925.

Single runs:
- `k0_Da1465_N256`
- `k0_Da14.65_N256`
- `k0_Da1465_N40`
- `k10.8_Da1465_N80`

To make 3D movies of any other run or pair, see "Making more" below.

## The fields and how each is measured

All quantities are converted to CGS with each run's own `[Units]` in `idefix.ini`. The unit attributes stored in the HDF5 dumps are 1.0, so they are not used.

| field | definition | colour scale |
|---|---|---|
| temperature T | `temp_K` [K] | log, 10^3.8 … 10^6.2 K |
| pressure p/k_B | `PRS` × ρ_u v_u² / k_B [K cm⁻³] | asinh stretch of log₁₀(p/p₀) about p₀/k_B = 160 K cm⁻³: s = asinh(log₁₀(p/p₀)/0.06)/asinh(0.7/0.06). The ends are ±0.7 dex (32 and 800 K cm⁻³; the outermost ticks are 40 and 640). Small departures from isobaric show up while the extremes stay on scale. |
| passive scalar C_hot | `TR0` (1: gas that started hot, 0: started cold) | linear, 0 … 1 |
| shear velocity v_x/c_s,hot | `VX1` × v_u / c_s,hot, with c_s,hot = (γ k_B χ T_cl / (μ m_p))^½ = 150 km s⁻¹ (γ = 5/3, χ T_cl = 10⁶ K, μ = 0.609). The code's velocity unit v_u is the shear speed, so v_u/c_s,hot is the run's shear Mach number 𝓜; the cold gas moves at +𝓜/2, the hot gas at −𝓜/2. | asinh stretch s = asinh(v/0.05)/asinh(0.6/0.05): linear below ≈0.05, logarithmic above, ends ±0.6. One fixed scale for every run (bulk speeds from ±0.03 at 𝓜 = 0.067 to ±0.46 at 𝓜 = 0.92), so pairs and sets share it. |
| cooling emissivity ε = n_H²Λ | `E_dot_cool` / cell volume [erg s⁻¹ cm⁻³] | log. For one run: 4 dex below its top (the 99.9th percentile rounded up to 0.5 dex), held fixed within each product. **Runs shown together** (a 3D pair, a comparison set) **share one scale**, from the lowest run's top − 4 dex to the highest top (6 dex for Da 14.65 vs 1465, 11 dex for an eight-run Da set; `vis_common.common_erange`), so every quantity has the same colour range in every panel. |

Notes:
- **ε is the instantaneous emissivity, not the cooling applied by the solver.** At high Da it is dominated by near-floor gas at 1.0–1.2×10⁴ K (84 % of ∑ε at Da 1465, 99.8 % at Da 2.9×10⁵), which overestimates the applied cooling. Quantitative budgets use `delta_eng_total_cool` instead (Q_layer).
- `E_dot_cool` is zero at T ≤ 10⁴ K and where the hot-gas scalar TRG > 0.99, as in `setup.cpp`.
- z_mid is the first plane, counted from the cold side, whose plane-median T exceeds T_mix = 10⁵ K. This is the analysis scripts' definition. The frame boost keeps it within 9.94–10.07 L, and every movie holds its window at the run's median z_mid.
- Times are t/t_cc = t_code/10 for every run, shear runs included. Dumps are 0.05 t_cc apart.

## Colour maps

| field | dark theme | light theme |
|---|---|---|
| T | `cmr.fusion_r` [0.16, 0.84] | `RdYlBu_r` |
| p/k_B | `cmr.iceburn` | `PuOr_r` |
| C_hot | `cmr.pride` [0.16, 0.76] | `cmr.pride` [0.16, 0.76] |
| v_x/c_s,hot | `cmr.watermelon` (green, black at 0, pink) | `PiYG_r` (green, white at 0, magenta) |
| ε | `cmr.ember` | `cmr.sunburst_r` [0, 0.7] |

[a, b] means the slice a…b of the map. **The lowest and highest value of every field have clearly different colours in both themes.** `vis_common.check_colormaps()` enforces it: it requires the two ends to differ by CIEDE2000 ≥ 35, and the light theme's pastel walls by ≥ 20. Every driver runs this check before rendering. The full `cmr.fusion_r` and `cmr.pride` fade to near-black at both ends (ΔE 14 and 7), which is why they are sliced.

## The 3D renderings

The renderer (`vr.py`) is a ray caster written for this, using numba on the CPU. It uses a perspective camera, trilinear sampling (periodic in x, y), emission–absorption transfer functions and Phong-lit translucent isosurfaces. The key light is fixed to the camera, so shading is the same from every view. The box's far walls are painted with the field. In the light theme the walls are lifted 60 % toward white, so they stay pastel. Rays per pixel: 4 in stills (2 at N ≥ 128), 2 in movies at N ≤ 80, 1 in movies at N ≥ 128, which are finely sampled anyway.

| look | what is drawn |
|---|---|
| `T` | isosurfaces T = 2×10⁴ K (the cold-gas surface, nearly opaque), 10⁵ K and 4×10⁵ K (faint shells); haze of mixed gas between |
| `P` | haze where p/k_B departs from 160 K cm⁻³, more opaque the larger the departure |
| `tracer` | the passive scalar: haze of mixed gas (opacity ∝ sin² πC_hot) and the C_hot = 0.5 surface |
| `vx` | v_x/c_s,hot: haze where the gas moves at speeds between the two bulk flows (opacity ∝ sin²(π\|v_x\|/(𝓜/2))) and faint surfaces at v_x = ±𝓜/4 |
| `edot` | ε as glowing emission, opacity rising as the cube of its place in the 4-dex range |
| `glow` | ε glowing on the cold-gas surface (T = 2×10⁴ K), seen from the cold side, where the emission sits |

Every 3D panel uses one camera. Views change only in the movies.

## Streamlines

The velocity field is drawn as streamlines with arrowheads (`flowlines.py`): thin lines on every slice
of v_x/c_s,hot (in-plane v_x, v_z at y = L/2), solid shaded tubes in every 3D rendering (v_x, v_y, v_z),
whatever field the rendering shows.
- **Seeds** are fixed in the frame of the box, closer together near z_mid where the flow turns.
  Slices: one every 0.22 L within 0.55 L of z_mid (x stepping through the box by the golden ratio),
  one every 0.5 L beyond (alternately at x = 0.3 L and 0.7 L). 3D: three on each of seven levels,
  (z − z_mid)/L = −1.05, −0.5, −0.25, −0.05, 0.15, 0.4, 0.85 (x, y from a low-discrepancy sequence).
- **Each line** is traced both ways from its seed along v/|v| (fourth-order Runge–Kutta, trilinear
  interpolation) for 0.32 L of arc each way, and stops at the box's faces. It is a streamline of the
  velocity at that instant, not the path of a parcel. In 3D the velocity is block-averaged to about
  64 cells per L first.
- **One arrowhead per line**, at the middle of its length, pointing downstream, in an accent colour:
  gold (dark theme) or orange (light), with a dark outline on the slices and a dark rim in 3D. Lines are
  white with a dark edge (dark theme) or near-black with a white edge (light).
- **In 3D** the tubes are ray-cast cylinders and cones, lit like the renderings and dimmed by the
  rendered volume in front of them (the look's own haze and surfaces), so a tube behind the cold-gas
  surface fades as if it were inside the gas.
- **In movies** an in-between frame traces the blend of the two dumps' velocities (each carried by the
  mean flow, as the images are), so the lines move continuously; each head stays at its line's middle.

## Colour bars

Every colour bar has its ticks **inside the bar, on the side of the tick labels**: thick (a fifth of the
bar's thickness, 1.6–3 pt), the major ones reaching 55 % of the way across. Each tick is black or white,
whichever has the larger contrast ratio with the bar's colour at that tick (`vis_common.inward_ticks`),
so every tick stays visible on every part of every map, in both themes.

## Movies: smooth and crisp

- **Format:** 1920 × 1080, 30 fps, H.264 High, CRF 15, yuv420p, `+faststart`. This plays in PowerPoint, Keynote and browsers.
- **Four frames per dump interval** (half the first version's pace; `movie.SPEED = 0.5` doubles every frame count, the camera moves and pauses included; the 0.8 s card and 0.5 s turn are fixed). An in-between frame is built by carrying each of the two dumps to the in-between time with the plane-mean flow: each z-plane is shifted along x by its mean v_x. The shear moves structure by ±0.25 L per interval, and this shift carries that motion exactly. The two carried dumps are then rendered (or colour-mapped) separately and blended **as images**.
  - Blending the scalars instead would invent gas. A front that moved between dumps would leave 10⁵ K "mixed gas" that exists in neither dump, flickering on every other frame.
  - Image blending only superposes the two real states, which reads as a slight motion blur of the residual turbulence.
- **Title card** (`titlecard.py`): the banner spans the whole frame: a veil over all of it, two gold double rules running edge to edge across the full width, and between them, at the centre, the title on one line, a small ornament and the parameters (what differs between the runs first, e.g. Da = 14.65 vs 1465, or 0.1465 … 7.324×10⁵ for a set, then the fixed ones). The first frame, blurred and dimmed, shows faintly through the veil; the turn pulls it into focus while the banner fades out in the first 60 % of the 0.5 s.
- **Camera paths:** piecewise-cubic monotone (PCHIP) keyframes over the run. Excursions ease in and out (sin²), field changes cross-fade (smoothstep), and a field's colour bar fades out before the next fades in. While the play is paused, two pause bars follow the time.
  - Single runs: the box lies across the frame.
  - Pairs: the boxes stand side by side, hot gas on top, and orbit slowly about the vertical.
- **Letterbox bands** fade the frame back to its background under the time and the colour bars. The text stays legible whatever the camera puts behind it.
- **No explanatory text in the frame.** Besides the time, a movie shows only short labels: field names, the runs' labels, axes, colour bars, and the 3D boxes' "hot 10⁶ K" / "cold 10⁴ K" end labels. The run's parameters are on the title card.
- **What is out of date** is decided by `vis_common.up_to_date`: a product made before its kind's `STALE_BEFORE` is made again. The cut-off is 21 Dec 2026, 14:22, for movies and stills alike (the fifth field, the streamlines and the colour bars' ticks changed every product), and `STALE_STILLS` names every still. No `--overwrite` is needed, and a resubmitted job keeps what it already remade.
- **Earlier names:** `vol4_<theme>.png` and `<name>_quad_*.mp4` of the four-field version are replaced by `vol_fields_<theme>.png` and `<name>_fields_*.mp4`; the old files are deleted once the new ones are made.

## Running the scripts

### Setup

The scripts need Python 3 and the eight packages in `requirements.txt`: numpy, scipy, matplotlib,
h5py, numba, cmasher, Pillow and imageio-ffmpeg, pinned to the versions they were tested with
(Python 3.14.3). Nothing else has to be installed: imageio-ffmpeg brings its own ffmpeg, and the font
(Open Sans) is bundled in `fonts/`.

The project's `trml` venv has them all. To install them there, or into a new environment, with uv:

```bash
cd test/HD/trml/python/visualization

# into the trml venv (it already has them: this changes nothing)
uv pip install --python ../../trml/bin/python -r requirements.txt
PY=../../trml/bin/python

# or into a new venv
uv venv --python 3.14 ~/venvs/trml-vis
uv pip install --python ~/venvs/trml-vis/bin/python -r requirements.txt
PY=~/venvs/trml-vis/bin/python
```

Two environment variables are worth setting where the home directory is slow or not writable (the
slurm jobs point both at node-local `/tmp`): `NUMBA_CACHE_DIR` (numba's compiled kernels: the first
run compiles them, later runs load them) and `MPLCONFIGDIR` (matplotlib's font cache). Set
`OMP_NUM_THREADS=1`: the scripts' parallelism is their worker processes and numba threads.

### Inputs and outputs

- **Inputs:** the runs are the directories listed in `../trml_analysis_runs.md` (links resolved, each
  run once). Each needs its `idefix.ini` (units from `[Units]`, box, grid) and its dumps
  `xdmf/data.NNNN.flt.h5`, one every 0.05 t_cc. Nothing else is read.
- **Outputs:** everything is written in this directory (see *What is where*). `cache/` keeps each
  run's z_mid track after its first use.
- The drivers can be started from any directory: they find their own.

### A full production

The five drivers, in this order. The first four are independent of each other; the index is made from
what they wrote:

```bash
$PY make_run_stills.py       # the stills of every run
$PY make_slice_movies.py     # every run's slice movies: full and zoom, both themes
$PY make_compare.py          # the 26 comparison sets: stills and gallery movies
$PY make_movies3d.py         # the 3D movies of the registry (make_movies3d.py --list)
$PY make_index.py            # index.html and thumbs/
```

On one 40-core machine this takes several days, mostly the 3D movies (see *Cost* below), so the
production runs on the cluster (*On the cluster*).

Options every driver except `make_index.py` takes:

| option | effect |
|---|---|
| `--themes dark` | one theme only (default `dark,light`) |
| `--overwrite` | remake everything selected (by default a product made after the cut-off `vis_common.STALE_BEFORE` is skipped, so an interrupted run resumes) |
| `--workers W --threads T` | W worker processes with T numba threads each (not `make_movies3d.py`, which takes `--threads` only): keep W × T at or below the cores, and mind the memory, about 25 GB per worker on an N = 256 run, under 1 GB at N = 40 |
| `--shard I/N` | part I of N of the selection (the slurm arrays use it); not `make_movies3d.py`, whose cluster tasks are `--task K` |

### Making part of it

Runs are named by their tag, the folder name under `runs/`: `k<κ/κ_Sp>_Da<Da>_N<N>_M<shear Mach>`,
e.g. `k0_Da1465_N40_M0.665`.

```bash
# per-run stills and slice movies: one run, a group of runs, a range of resolutions
$PY make_run_stills.py   --tag k0_Da1465_N40_M0.665 [--themes dark]
$PY make_run_stills.py   --kind dascan --maxN 80 --workers 4 --threads 8   # dascan | res | mach
$PY make_slice_movies.py --kind res --minN 128 --workers 2 --threads 8
$PY make_slice_movies.py --dry-run                 # list what would be made (also make_run_stills.py)

# comparisons: list the sets, make some
$PY make_compare.py --list
$PY make_compare.py --set da_k0 --set shear_Da1465 [--no-movies | --no-stills]
$PY make_compare.py --group kappa                  # da | kappa | shear | resolution

# 3D movies: the registry, one item, or any pair or run by tag
$PY make_movies3d.py --list
$PY make_movies3d.py --only da_k0_N256 --threads 32
$PY make_movies3d.py --only da_k0_N40 --themes dark --n-dumps 20     # quick test: the first 20 dumps
$PY make_movies3d.py --pair k0_Da1465_N80_M0.665 k2.164_Da1465_N80_M0.665 --name kappa2_N80 \
        --labels '$\kappa = 0$' '$\kappa = 2.16\,\kappa_\mathrm{Sp}$'
$PY make_movies3d.py --single k0_Da1.465e+05_N40_M0.665 [--kinds solo,cycle,fields] [--zoom]
$PY make_movies3d.py --list-tasks                  # the cluster array: task -> item, theme, full or zoom

$PY make_index.py                                  # rebuild index.html
```

`run_after.sh PID[,PID...] command ...` starts a command once all the given processes have exited, to
queue work on a workstation.

### On the cluster

The production runs are slurm jobs on `p.24h` (one whole node each, 40 cores,
180 GB; the scripts follow `../multiphase-integral-scales.slurm`).  Submit from
anywhere; they run in this directory and log to `logs/slurm/<job>.<id>_<task>.out`:

```bash
sbatch slurm/viz-stills.slurm      # array 0-3: per-run stills, a quarter of the runs each
sbatch slurm/viz-slices.slurm      # array 0-3: per-run slice movies
sbatch slurm/viz-compare.slurm     # array 0-2: the 26 comparison sets (stills + gallery movies)
sbatch slurm/viz-movies3d.slurm    # array 0-31: one 3D item, one theme, full or zoom (--list-tasks)
sbatch --dependency=afterany:<ids> slurm/viz-index.slurm    # index.html once they are over
```

- The parts are fixed by the run list (`--shard I/N`, `vis_common.shard`), not by
  what is already done. Tasks that start at different times never write the same file.
- Everything finished is skipped. To resume after a time-out or a failure, submit the same script again,
  or only the tasks that need it: `sbatch --array=2-3,24-25 slurm/viz-movies3d.slurm`.
- Movies are written as `*.part.mp4` and renamed when complete. A killed task leaves only
  `.part` files, and they are overwritten on the next pass.
- Workers and threads can be set at submission: `WORKERS=6 THREADS=6 sbatch slurm/viz-stills.slurm`.
- `slurm/viz-env.sh` sets the venv python and one numpy thread. It also builds node-local
  numba and matplotlib caches under `/tmp` (removed at exit).
- `logs/slurm/jobs.txt` records the submitted job ids.

Cost on one 40-core node, at half speed, five fields, with the streamlines:
- a single N = 256 run, one theme (5 solo, 5 cycle, fields; 11 movies): 6086 distinct renders, a box
  0.7 s and the five panels 2.6 s, twice that for an in-between frame, which blends two: about 3.5–4 h;
- a 3D pair of N = 256 runs, one theme (10 movies): 5205 renders of 1.2 s: about 4–4.5 h; N = 40
  pairs take about a third of that;
- stills of a run: about 1–2 min; a run's slice movies (full and zoom, two themes): about 8 min of one worker.

Time limits: 10 h for a 3D task (a task writes all its movies at once and loses them all if it is
cut off), 12 h for a comparison part, 9 h for a slice-movie part, 3 h for a stills part.

## Code

| module | role |
|---|---|
| `vis_common.py` | run list, units, reading windows of dumps, field definitions and scales, themes, colour maps (+ the end-contrast check) |
| `vr.py` | the ray caster |
| `styles.py` | views, transfer functions and looks, wall and light settings |
| `interp.py` | mean-flow carrying of a dump to an in-between time |
| `flowlines.py` | the streamlines: seeds, tracing (RK4 on v/\|v\|), the slices' lines and arrowheads, the 3D tubes and cones (ray-cast, lit, dimmed by the volume in front) |
| `compose.py` | frame furniture: titles, colour bars, end labels, bands, cameras (the movies' own layers: `movie_layer_*`, `blit_time_centre`) |
| `titlecard.py` | the title card that opens every movie, and its turn into the first frame |
| `figures.py`, `slices.py` | the still slides |
| `movies3d.py`, `movie.py` | the 3D movie engine, timelines and camera choreography, ffmpeg writer |
| `slicemovies.py` | slice and gallery movies |
| `compare_sets.py` | the comparison sets |
| `make_*.py` | the drivers (`make_examples.py` fills `examples/`) |
| `run_after.sh` | runs a command once a given process has exited (for queueing on a workstation) |
| `slurm/viz-*.slurm`, `slurm/viz-env.sh` | the cluster jobs and their shared environment |
| `.github/workflows/pages.yml` | publishes this README as a web page with the example movies as players (GitHub Pages); the page's sources are on the `webpage` branch |

Dependencies: the eight packages of `requirements.txt` (numba was installed into the trml venv for this). The font is Open Sans, Apache License 2.0. It is copied into `fonts/` from the system package `google-opensans-fonts`, licence in `fonts/LICENSE.txt`. `vis_common.register_fonts` adds it where the system copy is missing, as on the compute nodes.

## Licence

The code in this directory is released under the MIT License (`LICENSE`). The Open Sans fonts
bundled in `fonts/` are not covered by it: they keep their own Apache License 2.0
(`fonts/LICENSE.txt`).
