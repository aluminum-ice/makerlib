# Deferred

Known gaps and ideas, not yet designed. An item that grows a design doc leaves this list, and the
doc links back to it. This is a list, not a commitment, and it is edited freely.

## Strain and fit

- SnapHook and SnapPeg print standing (strained across the layers) but default to
  `layers="along"`, to keep 2 %. Switch once the strain coupon has calibrated `across`.

## Releases

- Remove v0.24's `fast=False` and `merge2d=False` switches in v0.25.0 (0005).
- Remove the build record's flex `margin` key, a deprecated copy of `headroom` that was due to go
  in v0.23.
