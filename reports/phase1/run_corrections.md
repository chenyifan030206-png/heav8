# Phase I run correction log

On 2026-12-01 the learning-curve implementation was corrected before the research report was frozen. The initial trial derived the three-fold inner seed from the subset-order seed and outer fold. The locked protocol derives it from the outer repetition and fold only. The corrected run uses the frozen main outer seed-42 inner seed for each subset. Subset permutations 100–109 and all candidate configurations remain unchanged. Initial trials remain archived as exploratory and are excluded from gate calculations.

Exactly identical training memberships, input coordinates, seed and query fold can reuse their realized learning-curve fit and inner trial record. Both the first fit and reuses are identified in the log. The cache is scoped to one outer fold and target and never includes test labels.

For fixed TabPFN sensitivity fits beyond seed 42 there is no inner parameter selection. The principal seed-42 nested selector scores fixed TabPFN methods in all three inner folds. Learning-curve Fast fits use audited three-fold inner memberships for each eligible subset and do not score or tune the single official configuration there. Each outer learning-curve prediction uses a real local fit or an exactly identical cached fit. Earlier already-executed inner scores are retained in their source archives.

For cross-family selection, an inner MAE tie within 1% uses the listed model order, then feature dimension and registry order. The primary report records the selected family, feature, score and prediction run for each outer fold. The per-family numerical comparisons are unchanged by this selection rule.

The first publication CI detected a split-manifest SHA mismatch. The Windows working-tree split JSON had CRLF endings and the committed Git blobs had LF. The published split blobs were preserved byte-for-byte and the four split hashes were recomputed over canonical LF. The ISO-normalized source units, JSON memberships, track IDs, outer partitions, inner partitions, and all numeric results use the same content already evaluated.
