# 0042: A rounded root for snap hooks

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

`SnapHook` prints standing, so pushing the hook back pulls its layers apart at the root, on the outer face. The corner there is drawn
sharp and prints at about 0.1 to 0.2 mm, which stresses it 1.7 to 2.3 times as much as the tab beside it. `corner_r` rounds the tip, and
`gusset` thickens the inner face, which is squeezed and not opened.

## 2. Evidence

- **Broke:** a small case's lid had four hooks 1.2 mm thick with sharp roots, in PETG. They passed the check at 0.94 % and broke at once.
- **Held:** a downloaded aquarium cover's tabs, which bend about 3.4 % by the same sum and also print standing, lasted about two years.
  They were PETG, as far as remembered.

## 3. Design

**`SnapHook(root_r=0.5)`** rounds the root on both faces, or on the outer one only beside a gusset. A third of the tab's thickness is
a good size:

| Tab | Drawn sharp | `root_r` 0.4 | 0.6 |
|---|---|---|---|
| 1.2 mm | 1.7 to 2.1 | 1.4 | 1.3 |
| 1.6 mm | 1.8 to 2.3 | 1.5 | 1.3 |

(How many times more the corner is stressed than the tab: `flex.fillet_factor`.)

It stands out from the outer face, so a wall that comes down to the root needs its edge cut back by `root_r`. `stop()` asks for a gap over
it. The strain counts the thicker root, as it does a gusset's, and the interface records `root_r_mm`.

```python
SnapHook(width=8, thickness=1.2, length=15, catch_at=12, hook=0.75, root_r=0.5, material="PETG")
```

## 4. Output

Off by default, and every STL is then identical.

## 5. Strain and fit

No limit changes.

## 6. Alternatives

- **A lower limit across the layers (PETG 0.9 %, from 1.5).** It would have refused the hooks that broke, and also the cover's tabs that
  held at nearly four times that. Strain alone doesn't tell the two apart. The corner is one possible reason and poorly bonded layers another;
  neither was tested.
- **On by default.** It would change every design that uses the block, and foul walls that reach the root.
- **Refusing a sharp root.** The same evidence is against it.

## 7. Non-goals

`SnapPeg` and the other snaps, and proof that the fillet would have saved the hooks: nobody has printed the pair.

## 8. Testing

The default unchanged, the added volume on each face, the strain, the gusset beside it, the stop's gap, and the refusals.

## 9. Migration

None.
