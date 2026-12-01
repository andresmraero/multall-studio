# Third-party software: Multall-open (J. D. Denton)

All the flow calculations in Multall Studio are done by the **Multall-open** design
system written by **Prof. John D. Denton** (Whittle Laboratory, University of Cambridge):

| Program | Version | Role |
|---|---|---|
| MEANGEN | 17.4 | 1D mean-line design |
| STAGEN | 18.1 | blade geometry and grid generation |
| MULTALL | Multall-open 20.9 | 3D Navier-Stokes solver |

- Official website and download: https://sites.google.com/view/multall-turbomachinery-design
- Reference: Denton, J. D. (2017). *Multall—An Open Source, Computational Fluid Dynamics
  Based, Turbomachinery Design System*. Journal of Turbomachinery, 139(12), 121001.
  https://doi.org/10.1115/1.4037819

**Please cite Denton (2017) in any work that uses results obtained with Multall Studio.**

## Licence status

Multall-open is distributed freely by its author, but it is published without an explicit
licence. Its copyright belongs to J. D. Denton. The MIT licence of this repository does
**not** apply to it, and the author of Multall Studio claims no rights over it.

Multall-open is included here, and in the Windows installer, only so that the application
works out of the box, for non-commercial academic use and with full attribution. If the
author or the University of Cambridge would prefer it not to be redistributed this way,
please open an issue or get in touch and it will be removed promptly.

## Changes to the original sources

The sources in `fuentes_windows/` are the original Multall-open files with only these
changes, needed to build and run them on Windows (each marked with `[win]`):

- `meangen-17.4.f` (line 61) and `multall-open-20.9.f` (line 91): the `OPEN(... '/dev/tty')`
  statement is commented out.
- `commall-open-20.9`: smaller array limits (IM ≤ 48, JM ≤ 1200, KM ≤ 64, and the related
  multigrid limits) to reduce memory use. The original values are kept in a comment.

`stagen-18.1.f` is unchanged. The numerical methods are unchanged.
