# Model reference

The model is one JSON object. `scripts/build.py` checks it and puts it into `assets/template.html`. `assets/` contains three complete models.

Text is plain text, and HTML is escaped. In explanation fields (`problem`, `thesis`, `what`, `why`, `addresses`, status texts, `details`, source texts, `intro`, `caption`, step `text`, `hand`, and the text of `note`, `compare` and `switch` options), backticks show as `code`. Names, labels, titles and table cells show backticks literally.

The build rejects any field that this reference does not list, so a misspelled field fails instead of being ignored. It also rejects values of the wrong type, and values outside the listed choices, such as an unknown `tone`.

## Top level

| Field | Required | Meaning |
|---|---|---|
| `title` | yes | Page title. |
| `problem` | no | One sentence: the problem being discussed. |
| `thesis` | no | One sentence: the idea in short. It is shown in handwriting under the title. |
| `illustrative` | no | A warning badge, for example "Illustrative sample: the numbers are invented". |
| `items` | yes | Every box, arrow, and group, keyed by ID. See *Items*. |
| `views` | yes | The maps. See *Views*. |
| `scenarios` | no | The walkthroughs. See *Scenarios*. |
| `sources` | no | `{ "T1": { "who": "Dev", "text": "…" } }`. These are the turns, files, or notes that items point to. They are listed in a folded section under the title. |
| `sourcesLabel` | no | Text of that folded section. The default is "Sources (N)". |
| `statusLabels` | no | Overrides the status names, for example `{ "agreed": "Confirmed in code", "proposed": "Inferred", "open": "Unclear", "gap": "Not checked" }`. |
| `start` | no | ID of the view or scenario to open first. |
| `startStep` | no | Zero-based step to open when `start` is a scenario. Use it in a temporary copy of the model to render a specific step. |

IDs of items, views, scenarios, edges and sources must start with a letter and contain only letters, digits, `_` and `-`.

## Items

Each box, arrow, and group has one entry in `items`. The same item can appear in several views.

| Field | Meaning |
|---|---|
| `label` | Required. One string. For a box, it is the name on the map. For an arrow, it is the name in the panel and the status lists; the text on the arrow itself is the edge's `label` in the view. |
| `what` | Required. What it is or does, in one or two plain sentences. |
| `why` | Why it exists or why the interaction happens. |
| `addresses` | For responsibilities: which problem this one solves. |
| `tag` | Small text under the label on the map, for example "new" or "changed". It has room for about 20 characters. It is not shown on `zone` or `problem` nodes. |
| `kind` | Small text above the title in the panel, for example "Component · new". This is free text. It is unrelated to the node `kind` in views. |
| `status` | `{ "agreed": "…", "proposed": "…", "open": "…", "gap": "…" }`. Use any subset. |
| `details` | List of implementation details. They stay folded in the panel. |
| `src` | List of source IDs. |
| `contains` | For responsibilities: item IDs of the parts inside. The responsibility's badges also show the statuses of these parts, and the panel links to them in the view that shows them. |
| `opens` | ID of the view that shows the inside of this item. Leave it out to use the view that shows the most items from `contains`. |

A box gets an "open" button when it has a view to open. The panel of the opened view links back to the map the reader came from. If the opened view has a group with the same ID as the box, that group is selected.

Status meanings:

- `agreed`: the sources explicitly settled it.
- `proposed`: someone suggested it and nobody confirmed it.
- `open`: the sources raise the question and leave it open.
- `gap`: the sources do not cover it, but the design depends on it. Gaps that you noticed while drawing belong here. Say in the text that they were raised while drawing.

Each status key holds one text. To record two open questions on one item, write both in that text as separate sentences.

On the map, badges mark boxes and arrows that have an open question (`?`), a gap (`!`), or a proposal that nobody confirmed (`P`). Agreed items have no badge. A view with a box that opens is an overview: each part there shows only its most important badge, in the order `?`, `!`, `P`. The panel still lists every status.

## Views

```json
{ "id": "design", "track": "Where we're going", "name": "The design",
  "intro": "…", "caption": "…",
  "nodes":  [ { "id": "receiver", "col": 1, "row": 0 } ],
  "edges":  [ { "id": "e2", "from": "receiver", "to": "inbox", "label": ["stores", "once"] } ],
  "groups": [ { "id": "zReceive", "members": ["receiver", "inbox"] } ] }
```

- `id`, `track`, `name`, `nodes` and `edges` are required. Use `"edges": []` for a view without arrows.
- `track` groups stations in the top track. Tracks appear in the order in which they first occur, and the stations of one track stay together.
- `intro` is shown in the panel. `caption` is shown under the map.
- `show` is a list of visuals under the map, for example a table that compares options. See *Visuals*.
- The panel counts every status found in the view, including the statuses of arrows and of the parts inside responsibilities. The reader unfolds a status to read its entries. Set `"board": false` to hide that list.

### Nodes

Nodes sit on a grid. Columns are 250px apart and rows 180px apart. A box is 160×64.

| Field | Meaning |
|---|---|
| `id` | An item ID. |
| `col`, `row` | Integer grid position. |
| `span` | Number of columns the box covers. The default is 1. |
| `kind` | Drawing style, not the item's `kind`: `external` (an outside system, drawn dashed), `zone` (a responsibility, drawn tinted), or `problem` (a problem, drawn in red). Leave it out for a normal part. |

Layout tips:

- Put the main flow left to right on row 0. Put supporting parts on row 1 and below.
- A box label is shown on one line if it fits, or else split at the one space closest to its middle. Each line holds about 14 characters per column of `span`. The build fails when a label does not fit. Shorten the label or give the box a larger `span`.
- The build fails if two boxes overlap, or if a straight arrow would pass through a third box. Move a box to fix it.
- The build warns when a view has more than seven boxes, not counting problem boxes.

### Groups

A group draws a shaded band with a label around some boxes in a view, usually to show which components belong to one responsibility.

| Field | Meaning |
|---|---|
| `id` | Required. An item ID, usually the item of a responsibility. Its `label` is the band's label, and clicking the band opens that item. |
| `members` | Required. Node IDs in this view. |

The band is the smallest rectangle around all members. The build fails if that rectangle also covers a box that is not a member, if two bands overlap or come too close for their labels, or if the label is too long for the band. Keep each group's members in one block of neighboring cells, and leave a free column or row between groups when needed.

### Edges

| Field | Meaning |
|---|---|
| `id` | Required on every edge. It must be an item ID, except on a `link` edge, which may use an ID that has no item. |
| `from`, `to` | Node IDs. |
| `label` | Text on the arrow: a string, or a list of strings for one line each. Use at most three lines, and at most two on a `back` edge. Between boxes in neighboring columns there is room for only 10 characters per line. |
| `back` | Draws a curve above the boxes. Use it for a reply that goes back to the sender. Both boxes must be on the same row. Only one `back` edge is allowed between the same two nodes. |
| `dashed` | Draws a dashed line, for example for something that happens later or periodically. |
| `link` | Draws a dotted line without an arrowhead. `to` may be another edge's ID, which links the node to the middle of that edge. Use it to attach a problem box to the interaction that causes the problem. A link that points to an edge shows no label. |

Routing is automatic. Boxes on the same row get a horizontal line, and boxes in the same column get a vertical line. Any other pair gets an elbow that runs along the start node's row first and then along the end node's column. The build fails if that path crosses a third box. For example, an arrow from (0,0) to (2,1) fails when a box sits at (1,0). Fix it by moving a box, or by reversing the arrow's direction when the meaning allows it.

Arrows may split from one start or merge into one end. The build fails when any other two arrows cover each other, such as A to B and B to A without `back`. It also fails when an arrow's label covers a box or another label, and warns when another arrow may run through a label.

Badges on an arrow appear in the middle of the arrow.

## Scenarios

```json
{ "id": "dup", "name": "Same event twice", "view": "design",
  "track": "Walk through it", "intro": "…", "example": true, "open": false,
  "steps": [ … ] }
```

- `view` is the map that the walkthrough runs on.
- `track` defaults to "Walk through it". Use the same track as a view to place the walkthrough next to it, for example a failure walkthrough in "Where we are".
- `open: true` draws the station with a dashed red outline. Use it for a walkthrough that exists to show an open question.
- `example: true` marks the "At this point" line of each step as example values.

### Steps

| Field | Meaning |
|---|---|
| `title` | Required. What happens, as a short sentence. |
| `focus` | Node, edge and group IDs to highlight. Everything else is dimmed. A group is also highlighted when all its members are lit. |
| `text` | One to three sentences of explanation. |
| `show` | Visuals for this step. See *Visuals*. |
| `status` | Status notes that apply to this step. |
| `details` | Folded implementation details. |
| `hand` | The state at this point, for example "evt_1001 · order 4411 · paid". |
| `whatif` | `[ { "label": "PayCo sends it again?", "to": "dup", "step": 1 } ]`. Each entry jumps to another scenario. `step` is zero-based and defaults to 0. |

## Visuals

Every visual takes an optional `caption`. Add `"example": true` when the values are invented.

| `type` | Fields | Use it for |
|---|---|---|
| `code` | `text` | A payload, a request, or a short snippet. |
| `table` | `cols`, `rows: [ { "cells": […], "state": "new" \| "changed" \| "rejected" \| "muted", "tag": "…" } ]` | Rows in a store, or a list of attempts. `tag` appears after the last cell. |
| `state` | `items: [ { "k": "Status", "from": "unpaid", "to": "paid", "tone": "good" \| "bad" } ]` | What changed. `from` and `tone` are optional. |
| `compare` | `sides: [ { "title": "…", "text": "…", "tone": "good" \| "bad" \| "neutral" } ]` | Today compared with the new design, or two options. |
| `note` | `text` | A short remark that fits no other visual. |
| `switch` | `label`, `options: [ { "label": "…", "text": "…", "show": [ … ] } ]` | Branches the reader can try, such as "recovers soon" and "keeps failing". Each option can contain further visuals. |
