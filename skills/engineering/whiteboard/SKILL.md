---
name: whiteboard
description: Run a whiteboard session as an interactive HTML page. Sketch a design, brainstorm, or existing code as a few boxes first, then open one box at a time, compare options, and walk through concrete cases. Use when the user asks to draw, diagram, map out, visualize or "whiteboard" a design, a current system, a planned change, alternative solutions, or how some code works. Prefer it for explaining an idea or an investigation to engineers. Do not use it for polished infrastructure or cloud architecture diagrams.
---

# Whiteboard

Build the page an engineer would draw at a whiteboard: first the big picture, then the details of one part or one interaction when someone asks. Work in rounds with the user, as colleagues do at a whiteboard: sketch, ask, then add detail. The page shows the parts, how they interact, and a short what/why for each part. Readers should be able to explain the idea to someone else after using it.

You do not write HTML. You write a JSON model, and `scripts/build.py` checks it and renders it with `assets/template.html`. All paths in this skill are relative to the skill's own directory, not to the user's project. The template handles layout, interaction, themes, and accessibility.

## What the page contains

- **Stations**, shown as a track at the top. A station is either a *view*, which is a map of boxes and arrows, or a *walkthrough* of a concrete case on one of those maps. Stations are grouped into tracks such as "Where we are" and "Where we're going". Readers move through them with Next and Back.
- **The map.** Boxes are parts, arrows are interactions, and shaded bands group parts into responsibilities. Clicking any of them opens its what, why, status, sources, and folded implementation details in the side panel.
- **Boxes that open.** A box with an "open" button leads to another map that shows its inside, and a link leads back.
- **Comparisons.** A view can show a table or a comparison under its map, for example to compare options.
- **Walkthroughs.** Each step highlights the parts involved and explains what happens. It can show small visuals, such as a payload, a table of rows, a before/after state, a comparison, or a switch with choices the reader can try. "What if…" buttons jump to another walkthrough.
- **Status.** Every claim is marked as agreed, proposed (not confirmed), open question, or not covered by the sources. Open questions, gaps and unconfirmed proposals also appear as badges on the map.

Read `references/model.md` before writing the model. Then read the example closest to the task:

- `assets/example-options.json`: an early sketch of a problem with two options to choose from. Invented.
- `assets/example-code.json`: a map of existing code, with one view inside each box that opens. It describes this skill's own build.
- `assets/example-model.json`: a complete page for a finished design discussion. Invented.

## 1. Decide what the page explains

Work from the material the user points to: the conversation, notes, code, or findings. Decide which question the page should answer. Decide also whether the material describes the current system, a proposed change, or both. Keep these separate. They usually become the "Where we are" and "Where we're going" tracks.

Ask only when the answer would change the page substantially. Otherwise build what the sources support and mark the rest.

## 2. Work in rounds

**Round 1: sketch.** Draw one view with three to five boxes, and no walkthroughs. When the user is choosing between solutions, add the option views described in section 4. Keep the text of each box short. Present the sketch, then ask one question: which box or option to open next. Suggest the one with the most risk or the most open questions, and say why.

**Later rounds: add detail.** Add only what the user asked for to the same model:

- To open a box, add a view of its inside and point the box to it with `contains` or `opens`. Leave the first map as it is, so the reader keeps the big picture.
- To follow a case, add a walkthrough.
- When the user corrects something or decides something, change the item and its `status`.

Read the code or the notes for a part when the user opens that part. Until then, mark what you did not read as a gap.

**Skip the rounds** and build the full page at once when the user asks for a finished page, when the page is for people outside the session, or when nobody is there to answer.

## 3. Stay faithful to the sources

The page must not look more certain than the discussion was.

- A suggestion that nobody confirmed is `proposed`, not `agreed`. This applies to suggestions made by an AI as well.
- If the page needs something that the sources never settled, write it as a `gap`. Do not invent an answer. If you notice a question while drawing, record it as a gap and say that it was raised while drawing.
- In a code investigation, code you did not read is not evidence that a behavior is absent. Use `statusLabels` so the labels match the situation, for example "Confirmed in code", "Inferred", "Unclear", and "Not checked".
- Invented values in walkthroughs, such as IDs, payloads, and rows, are examples. Mark them with `example: true`.
- Link each item to the source turns or files it comes from with `src`.

## 4. Choose what to draw

- Pick parts that answer the question. A box can be a responsibility or an actor. It does not have to be a service or a module. Do not draw an implementation boundary that the sources do not establish.
- Give each part a plain-language `what` and `why`. Keep file names, frameworks, and configuration in `details`, which stay folded.
- Draw an arrow only when the interaction helps explain the idea. Label it with what moves or happens.
- Keep constraints, branches, and feedback loops that change the meaning, even when they make the map busier.
- Keep each view to about seven boxes. If a view needs more, split it: show the responsibilities in one view and the components of each in another. The build warns about views with more than seven boxes.

A typical structure for a finished design discussion:

1. **Today**: the current flow, with problems drawn as problem boxes. Add one walkthrough of the failure.
2. **The main idea**: three or four responsibilities, with no implementation.
3. **The design**: the components, grouped into the responsibilities from the main idea.
4. **Walkthroughs** of the normal case, each edge case that the discussion covered, and each open question as its own walkthrough.

Drop any station that the sources cannot support. For a code investigation, a map of the current system with walkthroughs of the traced flows is often enough.

### Compare options

Use this structure when the user is looking for a solution or has not chosen one:

1. **The choice**: a view of the problem. Mark the item that needs the decision as `open`. In the view's `show`, add a table with one column per option and one row per criterion that matters to the user.
2. **One small view per option**, in a track named "Options". Draw two or three options that differ in a way that matters. Keep shared boxes in the same grid position in every option, so the reader sees only the difference when switching.

Mark an option that you came up with as `proposed`, and give each option at least one real drawback. State which option you recommend, and why, when you present the page. The user decides. After the decision, mark the chosen option as `agreed` with the reason, and set the `tag` of the main box in the others to "not chosen".

## 5. Write the text

Colleagues who were not in the discussion must understand every sentence. If the user has their own writing rules, follow those first.

- Use familiar words and short, complete sentences. Put one point in each sentence.
- Say who does what: "The processor marks the order paid", not "The order state is reconciled".
- Describe what software literally does. Software copies, stores, checks and sends. Only people know, decide and want.
- Name a box after what it is or does: "Receive and store", not "Resilient ingestion layer".
- Replace vague words such as "robust", "seamless", "scalable" or "leverage" with the concrete fact. If there is no concrete fact, remove the word.
- Use the literal word instead of a metaphor: "a job that finds missed events", not "a safety net".
- Explain a technical term where it first appears, or move it to `details`. Keep the exact names of files, fields, services and products.
- State each fact once.

Before you build, read every text in the model once and look for vague words, metaphors, unexplained terms and repeated facts. Leave the quotes in `sources` as they were said.

## 6. Build

Save the model and the page side by side, so a later session can continue from them. Use the location the user names. Otherwise use a `whiteboards/` folder in the project, or the current folder when there is no project, and name both files after the subject: `whiteboards/checkout.json` and `whiteboards/checkout.html`. Do not commit them unless the user asks. Put temporary copies and screenshots in the scratchpad directory.

If the user wants to continue from a page whose model is missing, read the model from the page: it is the JSON inside `<script id="model">`.

Then run:

```bash
python3 <skill-dir>/scripts/build.py MODEL.json OUT.html
```

The script lists the problems it finds, such as unknown or misspelled fields, values of the wrong type, unknown IDs, overlapping boxes or bands, arrows that pass through boxes or cover each other, labels that do not fit or overlap, and bad what-if targets. It also prints warnings, which do not stop the build. Fix each one or decide that it is acceptable. Its size checks estimate text width, so still look at the rendered page. It does not check meaning or wording. Fix the model and run it again until it passes. Never edit the generated HTML by hand. Change the model or the template instead.

## 7. Check the rendered page

Render the page and look at it. If Chrome is available, use headless Chrome:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu \
  --hide-scrollbars --window-size=1400,1700 --virtual-time-budget=3000 --screenshot=OUT.png "file://$PWD/OUT.html"
```

The tall window keeps the step card in the screenshot. In the first round, check every view and at least one step of each walkthrough. In later rounds, check the stations you changed. To open a different station, set `start` in a temporary copy of the model, and set `startStep` to open a later step of a walkthrough. Look for labels that overflow their boxes or collide with arrows. Also check a narrow window 500px wide. Headless Chrome does not go narrower, and a screenshot requested at a smaller width is cropped. If you could not render the page, say so, and do not claim that the layout was checked.

## 8. Independent review

Ask a subagent to review the page before you present a full page, and again after a change to its main idea or structure. Skip the review for sketches and for small revisions, such as a renamed box, one opened box, or a changed status, because the user reviews those in the conversation. Give it the user's goal, the raw sources, the model, and the built page. Do not give it your conclusions. Ask it to check that:

- a reader understands the main idea without opening anything;
- every part has a clear what and why, and the interactions are clear;
- nothing is shown as more certain than the sources are, and no order, boundary, or decision is invented;
- the text follows the writing rules in section 5;
- technical details stay folded, while constraints that change the meaning stay visible;
- each walkthrough explains something that the map alone does not.

Fix what it finds. If you cannot resolve a finding, report it to the user. If no subagent is available, say that the review did not happen.

## 9. Present

Publish or share the page in the way the host supports. Tell the user in two or three sentences what the page covers, which open questions and gaps it shows, what you could not verify, and where the model and the page are saved. During a session, end with the question for the next round. For a finished page, ask which part is unclear or too detailed, and change that part in the model.
