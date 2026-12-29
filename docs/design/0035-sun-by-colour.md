# 0035: Sun temperature by colour

- **Status:** Proposed
- **Implemented:** –
- **Supersedes:** –

## 1. Problem

A material report judges every outdoor part at 81 °C, a dark panel's temperature in Arizona
([0011](0011-material-reports.md)). A white part runs about 25 °C cooler, which decides whether PETG will do.

## 2. Evidence

The outdoor designs (an antenna mount, a power box, a bike rack part) are all told PETG softens. Two of the three could be
printed in white.

## 3. Design

`r.service(environment="outdoors", colour="white")`, with `colour` one of `black` (any dark colour), `mid` or `white`. The
report's maximum becomes what that surface settles at (`plastics.sun_temperature`):

`absorbed × sun = radiated to the sky + lost to the air`

on a published hot, sunny day: 1000 W/m², 37 °C air, a moderate wind.

| Colour | Takes up | Mounted against something | Open at the back |
|---|---|---|---|
| black | 90 % | 80 °C | 59 °C |
| mid | 65 % | 68 °C | 53 °C |
| white | 40 % | 55 °C | 46 °C |

The report uses the mounted figure, the hotter, and gives the open one and the still-air one in a note. Without a colour
nothing changes. A colour with an environment out of direct sun is refused when both are named together, and otherwise
does nothing there. A car's interior isn't covered: glass makes it another sum.

## 4. Output

Every STL is identical. Reports and records change only where a colour is given.

## 5. Strain and fit

None.

## 6. Alternatives

- **An `open_back` parameter.** One more thing to declare, for a column that is a simplification. The note gives the number.
- **A list of named filament colours.** Their absorption isn't published, and some dark pigments reflect heat.

## 7. Non-goals

Heat made inside a part (it comes on top), a car's interior, and a colour that fades or gets dirty.

## 8. Testing

The paper's own black (82.6 °C at 0.95) and white (44.7 °C at 0.20), the measured dark panels (81 °C backed, 61 °C open), the
flags PETG raises by colour, a part's own colour, the record and the refusals.

## 9. Migration

None.
