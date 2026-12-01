# Audited dataset cards

Group counts use connected components of identical recipes and published dependency links. No report provided an unambiguous track-to-coupon or track-to-batch mapping. Missing IDs are null, with no guessed identifiers.

| ID | Tracks in the release | Conditions | Analysis groups | Coupons | Missing modeled responses |
|---|---:|---:|---:|---|---|
| HEA25 | 25 | 25 | 25 | Unknown | 0 across W, H, dilution and HV |
| HEA16 | 16 | 16 | 16 | Unknown | 0 across aspect ratio, dilution and nominal HV |
| IN71820 | 20 | 20 | 20 | Unknown | 0 across width, height and added area |
| SS316L45 | 45 | 45 | 45 | Unknown | 0 across W, H, added area and catchment |
| Ti64 | 125 parameter rows | 125 | 125 recipe identifiers | Unknown | No published numerical geometry in the release |
| HEA8_LOCAL | 0 | 0 | 0 | NA | Intended schema only |

## Measurement repeats

- HEA25 reports nine valid hardness data measurements aggregated per track. Geometry and its area/depth dilution calculations belong to the same track. The common 3 mm spot is fixed.
- HEA16 reports nine coating indents with extreme values omitted from its mean. Six substrate measurements in its methods are not training observations. The common 3 mm spot is fixed.
- IN71820 reconstructs above-substrate bead shape from 11 cross-section locations. The 21 normalized coordinates used for functional scoring inherit the original track dependence. The two power levels use different speed grids.
- SS316L45 profile-derived metrics average within the central 40 mm of each 60 mm track. Width, height, area and reported catchment all refer to the same track. Powder stream imaging records are not additional deposition replicates.
- Ti64 image entry numbers 13 to 62 map to a parameter-table row number. There is no geometry extraction and no quantified independence for those images.

See the Phase I data audit for source locations, canonical units, license evidence and each unresolved definition.
