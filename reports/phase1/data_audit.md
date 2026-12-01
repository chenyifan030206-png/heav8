# S0 source data audit

Locked parent 395cc5b2f861285545821217fde146f5576360a1. Sources accessed 2026-12-01. Processed tables contain adapted numerical data from the sources below. No experimental records were added.

| Dataset | Published rows | Recipe groups | Source and reconciliation |
|---|---:|---:|---|
| HEA25 | 25 | 25 | Huang et al., Materials 2025, DOI 10.3390/ma18194463 Tables 4–5. Independent HTML and PDF extraction matched all 200 non-ID cells. Matched by No. |
| HEA16 | 16 | 16 | Chen et al., Materials 2024, DOI 10.3390/ma17174243 Table 4. Independent HTML and PDF extraction matched all 96 non-ID cells. |
| IN71820 | 20 | 20 | Huang, Jamieson and Basak, Welding in the World 2026, DOI 10.1007/s40194-026-02629-2, Appendix 4–5. Both source tables downloaded and one-to-one IDs matched. A separate version-of-record PDF extraction subsequently matched all 300 non-ID cells without changing any release value. |
| SS316L45 | 45 | 45 | Ancalmo and Narra, Data in Brief 2025, PMC12351335 Tables 2–3. Inputs and responses joined by track number. Repository DOI returned HTTP 403. The companion paper is not counted again. |
| Ti64 | 125 parameter records | 125 distinct recipes | Arias et al., Zenodo DOI 10.5281/zenodo.19727700, parameter archive. These counts refer to recipes. No numerical geometry targets in the CSV. |
| HEA8_LOCAL | 0 | 0 | Empty schema. |

Core sources, Springer article and the Zenodo record indicate [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The SS316L publication is CC BY-NC-ND 4.0. The associated underlying experimental dataset is registered CC BY 4.0 in DataCite. This release re-expresses factual numerical data and adds normalized columns and identifiers. Raw downloads stay in the local ignored directory. The source manifest preserves URLs, retrieval status and SHA-256. The processed and split manifests identify the released inputs and group partitions.

No duplicate recipe rows or missing primary targets. Coupon IDs, batch IDs and their mappings to the tabulated tracks are unavailable. The split counts are independent-condition grouping assumptions. They do not establish plate-level or batch-level independence.

- **HEA25.** AlCoCrFeNi on 430 stainless steel. Means of nine valid hardness readings as described in §2.3, nominal HV0.2, 10 s dwell. Dilution averages the area and penetration-depth ratios in Eqs. 1–2. Width for No. 1 and No. 6 is exactly identical in both editions. HV of 254 (No. 12) and 296 (No. 23) retained. Fig. 4 is a plotted calibration. Visual reading and independent pixel-centroid extraction agree within 0.00033 g/s. Pixel reading allowance is ±0.00113 g/s and does not quantify calibration repeatability. The documented mass-coordinate sensitivity uses this source; primary features retain the native rpm proxy.
- **HEA16.** AlCoCrFeNi on H13, separately fitted. Table 4 identifies HV1. The methods report a 1 kg load and a hardened steel ball, which conflicts with the Vickers notation. Values are retained with the paper's nominal load and no conversion. Section 2.2 describes both the area ratio and its simplified depth ratio without an unambiguous statement of the Table 4 calculation. Only W/H is tabulated. The 16 runs are described as single passes. Numerical simulations and confirmation experiments elsewhere in the paper are excluded.
- **IN71820.** Target LP-DED process only. Coefficients describe the above-substrate bead profile. Width and height originate in cross-section measurements. Area is an integral of the original fitted curve, as specified by the authors. No coefficient row is treated as a separate experiment.
- **SS316L45.** Constant scan speed 7.5 mm/s and reported measured deposition feed 9.98 ± 0.83 g/min. Width, height and area are averaged over the center 40 mm. Reported spread fields stay separate. Catchment is derived from geometry and settings and is a target only.
- **Ti64.** Monitoring data are excluded. The macrograph ZIP has 50 valid image entries, numbered 13 through 62, each with a matching parameter-row number. A published numerical geometry table and independent group mapping were unavailable. No image-derived geometry results were created.

All split JSONs were frozen before training. Track IDs use source-number padding to give deterministic ordering. The inner seed is the first uint32 of NumPy SeedSequence with the outer seed and zero-based fold index as entropy.


