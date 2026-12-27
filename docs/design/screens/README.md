# Approved screen designs

These files show how the React page should look. They are a reference, not code to copy or run.
They use a small template format: `{{ name }}` is a value and `<sc-if>` / `<sc-for>` are conditions and loops.

| File | Screen |
|---|---|
| Main.dc.html | Upload |
| Review.dc.html | Review, with the document in the centre |
| Download.dc.html | Download: Ready |
| Draft.dc.html | Download: Draft |
| Blocked.dc.html | Download: Blocked |
| Paper.dc.html | The document page used by the other screens |

All text in them is made up. The API decides the real data and the possible actions.

## Colours and font

| Use | Value |
|---|---|
| Main colour: buttons, links, fixes | `#004e98` |
| Main colour, hover | `#003a72` |
| Highlighted fix in the document | `#c5daee` |
| Pale panels | `#e8f0f8`, `#f8f9fe` |
| Flags and Blocked | `#b3261e` |
| Text | `#14171f`, `#4a5160` |
| Font of the page | Inter |
| Font of the document preview | Tinos |

Define these once in the Tailwind theme and never repeat them in components.
