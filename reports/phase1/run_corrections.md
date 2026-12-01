# Phase I run correction log

On 2026-12-01 the learning-curve implementation was corrected before the research report was frozen. The initial trial derived the three-fold inner seed from the subset-order seed and outer fold. The locked protocol derives it from the outer repetition and fold only. The corrected run uses the frozen main outer seed-42 inner seed for each subset. Subset permutations 100–109 and all candidate configurations remain unchanged. Initial trials remain archived as exploratory and are excluded from gate calculations.

Exactly identical training memberships, input coordinates, seed and query fold can reuse their realized learning-curve fit and inner trial record. Both the first fit and reuses are identified in the log. The cache is scoped to one outer fold and target and never includes test labels.
