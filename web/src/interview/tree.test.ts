import { readFileSync } from "node:fs";
import type { PresentedResult } from "../contracts/presented.ts";
import { parsePresentedResult } from "../contracts/presented.ts";
import assert from "node:assert/strict";
import { test } from "node:test";

import { RELATIONSHIP_IDS, type RelationshipId, type Case } from "../api/case.ts";
import { locales, messages } from "../i18n/messages.ts";
import {
  generationLines,
  layoutTree as layoutModel,
  lineOf,
  NODE_HEIGHT,
  scrollDelta,
  treeDescription,
  dropEntry, estateModel, fitZoom, focusAfterRemoval, pinBox, placeholders, treeNeighbour, type EstateModel,
  type TreeLayout,
} from "./tree.ts";

function layoutTree(rows: readonly { id: string; relationship: RelationshipId }[], width: number) {
  const model: EstateModel = { people: rows.map(r => ({ ...r, personId: r.id, gender: "male", name: null, state: "normal", parentId: null })), placement: {} };
  return layoutModel(model, width);
}
const WIDTHS = [272, 327, 576, 1104];

function heirs(...relationships: RelationshipId[]) {
  return relationships.map((relationship, index) => ({ id: `h${index}`, relationship }));
}

function many(count: number) {
  const pool: RelationshipId[] = ["son", "daughter", "wife", "brother", "father", "grandfather", "son_of_son"];
  return heirs(...Array.from({ length: count }, (_, index) => pool[index % pool.length]));
}

function overlaps(a: { x: number; y: number; width: number; height: number }, b: typeof a) {
  return a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;
}

function check(layout: TreeLayout, count: number) {
  const boxes = [layout.deceased, ...layout.nodes];
  for (let i = 0; i < boxes.length; i += 1) {
    for (let j = i + 1; j < boxes.length; j += 1) assert.ok(!overlaps(boxes[i], boxes[j]), `${i} overlaps ${j}`);
  }
  for (const box of boxes) {
    assert.ok(box.x >= 0 && box.x + box.width <= layout.width, "inside the width");
  }
  for (const node of layout.nodes) {
    const outside = node.side === "start" ? node.x + node.width <= layout.spineX : node.x >= layout.spineX;
    assert.ok(outside, "node does not cross the spine");
  }
  assert.equal(layout.edges.length, count);
  assert.equal(layout.nodes.length, count);
  assert.ok(layout.spine.top <= layout.deceased.y, "the spine reaches the deceased");
  assert.ok(layout.spine.bottom >= layout.deceased.y + layout.deceased.height, "the spine reaches past the deceased");
  for (const edge of layout.edges) {
    const node = layout.nodes.find((item) => item.id === edge.id);
    assert.ok(node, "an edge has a node");
    const match = /^M(\d+) (\d+)H(\d+(?:\.\d+)?)V(\d+)$/.exec(edge.path);
    assert.ok(match, edge.path);
    const [, startX, startY, endX, endY] = match.map(Number);
    assert.equal(startX, layout.spineX, "starts on the spine");
    assert.ok(startY >= layout.spine.top && startY <= layout.spine.bottom, "starts within the spine");
    assert.equal(endX, node.x + node.width / 2, "ends at the node centre");
    assert.equal(endY, node.line <= 2 ? node.y + node.height : node.y, "touches the node edge");
  }
}

test("the lines are the table of the design notes", () => {
  assert.deepEqual(generationLines(), [
    { line: 1, relationships: ["grandfather", "paternal_grandmother", "maternal_grandmother", "maternal_grandfather"] },
    {
      line: 2,
      relationships: ["father", "mother", "uncle", "paternal_uncle", "paternal_aunt", "maternal_uncle", "maternal_aunt"],
    },
    {
      line: 3,
      relationships: [
        "husband",
        "wife",
        "brother",
        "sister",
        "paternal_brother",
        "paternal_sister",
        "maternal_brother",
        "maternal_sister",
        "son_of_uncle",
        "son_of_paternal_uncle",
      ],
    },
    { line: 4, relationships: ["son", "daughter", "son_of_brother", "son_of_paternal_brother"] },
    { line: 5, relationships: ["son_of_son", "daughter_of_son", "son_of_daughter", "daughter_of_daughter"] },
    { line: 6, relationships: ["son_of_son_of_son", "daughter_of_son_of_son"] },
  ]);
});

test("every relationship id has exactly one line", () => {
  for (const id of RELATIONSHIP_IDS) {
    assert.equal(generationLines().filter((line) => line.relationships.includes(id)).length, 1, id);
  }
  const listed = generationLines().flatMap((line) => line.relationships);
  assert.deepEqual([...listed].sort(), [...RELATIONSHIP_IDS].sort());
  for (const id of RELATIONSHIP_IDS) assert.ok(lineOf(id) >= 1 && lineOf(id) <= 6, id);
});

for (const width of WIDTHS) {
  for (const count of [0, 1, 2, 3, 7, 21, 50]) {
    test(`layout at ${width}px with ${count} heirs`, () => {
      check(layoutTree(many(count), width), count);
    });
  }

  test(`every relationship at once fits at ${width}px`, () => {
    check(layoutTree(heirs(...RELATIONSHIP_IDS), width), RELATIONSHIP_IDS.length);
  });
}

test("a phone keeps two sons one each side on one row", () => {
  const layout = layoutTree(heirs("son", "daughter"), 272);
  assert.deepEqual(layout.nodes.map((node) => node.side), ["start", "end"]);
  assert.equal(layout.nodes[0].y, layout.nodes[1].y);
});

test("the odd node goes on the inline-start side", () => {
  const layout = layoutTree(heirs("son", "daughter", "son_of_brother"), 1104);
  assert.deepEqual(layout.nodes.map((node) => node.side), ["start", "start", "end"]);
});

for (const width of [288, 600, 1280]) {
  for (const count of [6, 10, 50]) {
    test(`${count} sons stay on one row at ${width}px`, () => {
      const rows = heirs(...Array.from({ length: count }, () => "son" as RelationshipId));
      const layout = layoutTree(rows, width);
      check(layout, count);
      assert.equal(new Set(layout.nodes.map((node) => node.y)).size, 1, "one y");
      assert.ok(layout.width >= width);
      assert.equal(layout.spineX, layout.width / 2);
      for (const node of layout.nodes) assert.ok(node.x >= 8 && node.x + node.width <= layout.width - 8, "padding");
      // Direction-free: the first ceil(n/2) are inline-start, so a mirrored view reads the same order.
      const start = Math.ceil(count / 2);
      assert.deepEqual(layout.nodes.map((node) => node.side), layout.nodes.map((_, i) => (i < start ? "start" : "end")));
      assert.ok(layout.nodes.every((node, i) => i === 0 || node.x > layout.nodes[i - 1].x), "reading order");
    });
  }
}

test("six sons at 288px make a wider layout with a centred spine", () => {
  const layout = layoutTree(heirs("son", "son", "son", "son", "son", "son"), 288);
  assert.equal(layout.width, 720);
  assert.equal(layout.spineX, 360);
  assert.equal(layout.nodes[0].x, 8);
});

test("a layout that fits is exactly the viewport wide", () => {
  const layout = layoutTree(heirs("son", "son"), 1280);
  assert.equal(layout.width, 1280);
  assert.equal(layout.spineX, 640);
});

test("a child sits under its parent when the slot is free", () => {
  const people = [
    { id: "a", personId: "a", relationship: "son" as const, gender: "male" as const, name: null, state: "normal" as const, parentId: null },
    { id: "b", personId: "b", relationship: "son" as const, gender: "male" as const, name: null, state: "normal" as const, parentId: null },
    { id: "c", personId: "c", relationship: "son_of_son" as const, gender: "male" as const, name: null, state: "normal" as const, parentId: "b" },
  ];
  const layout = layoutModel({ people, placement: {} }, 1104);
  assert.equal(layout.nodes.find((n) => n.id === "c")!.x, layout.nodes.find((n) => n.id === "b")!.x);
});

test("a second child of the same parent keeps its row slot when the parent's slot is taken", () => {
  const person = (id: string, relationship: RelationshipId, parentId: string | null) =>
    ({ id, personId: id, relationship, gender: "male" as const, name: null, state: "normal" as const, parentId });
  const people = [person("a", "son", null), person("b", "son", null), person("c", "son_of_son", "b"), person("d", "son_of_son", "b")];
  const model = { people, placement: {} };
  const layout = layoutModel(model, 1104);
  const plain = layoutModel({ people: people.map(p => ({ ...p, parentId: null })), placement: {} }, 1104);
  const x = (l: TreeLayout, id: string) => l.nodes.find((n) => n.id === id)!.x;
  // One child takes the parent's slot; the other, finding it taken, keeps its own row slot.
  const under = ["c", "d"].filter((id) => x(layout, id) === x(layout, "b"));
  assert.equal(under.length, 1);
  const other = under[0] === "c" ? "d" : "c";
  assert.equal(x(layout, other), x(plain, other));
  const boxes = [layout.deceased, ...layout.nodes];
  for (let i = 0; i < boxes.length; i += 1) for (let j = i + 1; j < boxes.length; j += 1) assert.ok(!overlaps(boxes[i], boxes[j]), `${i} overlaps ${j}`);
});

test("lines run top to bottom around the deceased", () => {
  const layout = layoutTree(heirs("son_of_son", "son", "wife", "father", "grandfather"), 576);
  const y = Object.fromEntries(layout.nodes.map((node) => [Number(node.id.slice(1)), node.y]));
  // order given: son_of_son, son, wife, father, grandfather
  assert.ok(y[4] < y[3]);
  assert.ok(y[3] + NODE_HEIGHT <= layout.deceased.y);
  assert.ok(layout.deceased.y + layout.deceased.height <= y[2]);
  assert.ok(y[2] < y[1]);
  assert.ok(y[1] < y[0]);
});

test("order within a line follows the table, then the order added", () => {
  const layout = layoutTree(
    [
      { id: "a", relationship: "daughter" },
      { id: "b", relationship: "son" },
      { id: "c", relationship: "daughter" },
    ],
    1104,
  );
  const sorted = [...layout.nodes].sort((p, q) => p.x - q.x).map((node) => node.id);
  assert.deepEqual(sorted, ["b", "a", "c"]);
});

test("the layout is stable for the same input", () => {
  assert.deepEqual(layoutTree(many(9), 576), layoutTree(many(9), 576));
});

test("a new heir never changes x on other lines, and only moves y of lines below its own", () => {
  for (const width of [272, 576]) {
    const base = many(21);
    const before = layoutTree(base, width);
    for (const relationship of ["grandfather", "wife", "daughter", "son_of_son"] as RelationshipId[]) {
      const after = layoutTree([...base, { id: "new", relationship }], width);
      const own = lineOf(relationship);
      for (const node of before.nodes) {
        const same = after.nodes.find((item) => item.id === node.id);
        assert.ok(same);
        if (node.line !== own) {
          assert.equal(same.x - after.spineX, node.x - before.spineX, `${relationship} x of line ${node.line}`);
          assert.equal(same.side, node.side);
        }
        if (node.line < own) assert.equal(same.y, node.y, `${relationship} y of line ${node.line}`);
        // Ancestor nodes sit above the deceased, so a line above never moves for a line below.
      }
    }
  }
});

test("a heirs-only-below layout leaves the deceased at the top", () => {
  const layout = layoutTree(heirs("son", "wife"), 327);
  assert.equal(layout.deceased.y, 0);
  assert.equal(layout.nodes.length, 2);
  assert.ok(layout.nodes.every((node) => node.y > layout.deceased.y + layout.deceased.height));
  assert.equal(layout.spine.top, 0);
});

test("ancestors feed down: their bar is below them and the spine starts there", () => {
  const layout = layoutTree(heirs("father", "grandfather"), 327);
  const first = layout.nodes.find((node) => node.line === 1);
  assert.ok(first);
  assert.ok(layout.spine.top >= first.y + first.height);
  assert.ok(layout.nodes.every((node) => node.y < layout.deceased.y));
});

test("scrollDelta shows a node with the least movement on one axis", () => {
  const cases: [number, number, number, number, number][] = [
    // node start, node end, view start, view end, expected delta
    [100, 180, 0, 300, 0], // already shows
    [400, 480, 0, 300, 180], // below: bring its end to the view's end
    [-80, 0, 0, 300, -80], // above: bring its start to the view's start
    [-20, 60, 0, 300, -20], // partly above
    [250, 350, 0, 300, 50], // partly below
    [100, 200, 0, 60, 100], // larger than the view: its start
    [520, 640, 500, 800, 0], // offset view (on-screen coordinates)
  ];
  for (const [start, end, viewStart, viewEnd, expected] of cases) {
    assert.equal(scrollDelta(start, end, viewStart, viewEnd), expected, `${start},${end},${viewStart},${viewEnd}`);
  }
});

test("description includes relationship, numbered defaults and gendered states", () => {
  const model: EstateModel = { people: [
    { id: "a", personId: "a", relationship: "son", gender: "male", name: null, state: "died_before", parentId: null },
    { id: "b", personId: "b", relationship: "son", gender: "female", name: "Name", state: "died_later", parentId: null },
  ], placement: {} };
  for (const locale of locales) {
    const t = messages[locale].interview, d = treeDescription(t, model);
    assert.equal(d.deceased, t.treeDeceased);
    assert.equal(d.people[0].badge, t.treeDiedBefore.male);
    assert.equal(d.people[1].badge, t.treeDiedLater.female);
    assert.equal(d.people[1].secondary, "Name");
    assert.equal(d.people[0].secondary, null);
  }
});

test("pin keeps the whole box in LTR and negative-scroll RTL at every zoom", () => {
  for (const z of [0.6, 1.5]) for (const rtl of [false, true]) {
    const v = { width: 320, height: 280, scrollLeft: rtl ? -120 : 120, scrollTop: 400 };
    const p = pinBox({ x: 20, y: 0, width: 108, height: 112 }, v, z, 6, rtl);
    assert.ok(p.x * z >= 126 && (p.x + p.width) * z <= 434);
    assert.ok(p.y * z >= 406 && (p.y + p.height) * z <= 674);
  }
});
test("fit picks the largest allowed level and falls back to minimum", () => {
  assert.equal(fitZoom({ width: 300, height: 300 }, { width: 320, height: 320 }), 1);
  assert.equal(fitZoom({ width: 400, height: 400 }, { width: 340, height: 340 }), 0.8);
  assert.equal(fitZoom({ width: 400, height: 4000 }, { width: 320, height: 320 }), 0.6);
});

const base: Case = { id: "case", revision: 1, started_at: "", madhab: "hanafi", deceased: { gender: "male", estate: null }, heirs: [], deaths: [], heir_options: { blocked: [], invalid: {}, room: {} } };
test("lineage includes died-before people and ignores unshown/root endpoints", () => {
  const kase: Case = { ...base, heirs: [{ edit_options: { blocked: [], invalid: {}, room: {} }, id: "g", relationship: "son_of_son", gender: "male", name: null }], persons: [{ id: "s", relationship: "son", gender: "male", name: null, status: "died_before_or_with", death_order: null }], edges: [{ kind: "parent_of", from: "s", to: "g" }, { kind: "parent_of", from: "missing", to: "s" }] };
  const model = estateModel(kase, null, null), layout = layoutModel(model, 320);
  assert.equal(model.people[0].state, "died_before");
  assert.equal(model.people[0].parentId, null);
  assert.equal(model.people[1].parentId, "s");
  const parent = layout.nodes.find(n => n.id === "s")!;
  assert.equal(layout.nodes.find(n => n.id === "g")!.x, parent.x);
  assert.deepEqual(treeDescription(messages.en.interview, model).people.map(p => p.id), layout.nodes.map(n => n.id));
  assert.ok(layout.edges.find(e => e.id === "g")!.path.startsWith(`M${parent.x + parent.width / 2} ${parent.y + parent.height}`));
});
test("empty placement creates only permitted parent/spouse placeholders", () => {
  const model = estateModel({ ...base, placement: { root: [{ relationship: "father", link: "parent", blocked: false }] } }, null, null);
  assert.deepEqual(placeholders(model), ["parent"]);
});

test("blocked state uses only supplied evidence of the active estate order", () => {
  const served = JSON.parse(readFileSync(new URL("../../../api/contracts/preview-presented-fixtures.json", import.meta.url), "utf8"));
  const presented = parsePresentedResult(served.presented["Grandfather and brother under Hanafi"]);
  const kase: Case = { ...base, heirs: [ { id: "h2", gender: "male", name: null, relationship: "brother", edit_options: { blocked: [], invalid: {}, room: {} } } ] };
  assert.equal(estateModel(kase, null, presented).people[0].state, "blocked");
  assert.equal(estateModel(kase, null, null).people[0].state, "normal");
  const other: PresentedResult = { ...presented, evidence: presented.evidence.map(e => ({ ...e, order: 2 })) };
  assert.equal(estateModel(kase, null, other).people[0].state, "normal");
});
test("later estate resolves person aliases, excludes died-before and remaps deceased edges to root", () => {
  const options = { blocked: [], invalid: {}, room: {} };
  const kase: Case = { ...base, heirs: [{ id: "wife", gender: "female", name: null, relationship: "wife", edit_options: options }],
    persons: [{ id: "before", gender: "male", relationship: "son", name: null, status: "died_before_or_with", death_order: null }],
    deaths: [{ heir_id: "wife", order: 2, gender: "female", heir_options: options, heirs: [
      { id: "row", same_as: "h2", gender: "male", name: null, relationship: "brother", edit_options: options }
    ] }], edges: [{ kind: "parent_of", from: "wife", to: "h2" }] };
  assert.equal(estateModel(kase, null, null).people.find(p => p.id === "wife")?.state, "died_later");
  const model = estateModel(kase, "wife", null);
  assert.equal(model.people.length, 1);
  assert.equal(model.people[0].id, "row"); assert.equal(model.people[0].personId, "h2");
  assert.equal(model.people[0].parentId, null);
  assert.equal(model.people[0].state, "normal");
  assert.equal(treeDescription(messages.en.interview, model, "Wife (2nd death)").deceased, "Wife (2nd death)");
  assert.deepEqual(placeholders(model), []);
});

test("a person is labelled by the relationship stored on the open estate's own row, never the first estate's", () => {
  const options = { blocked: [], invalid: {}, room: {} };
  const kase: Case = { ...base, heirs: [
    { id: "w", gender: "female", name: null, relationship: "wife", edit_options: options },
    { id: "s", gender: "male", name: null, relationship: "son", edit_options: options },
  ], deaths: [{ heir_id: "s", order: 2, gender: "male", heir_options: options, heirs: [
    { id: "r", same_as: "w", gender: "female", name: null, relationship: "mother", edit_options: options },
  ] }] };
  const first = treeDescription(messages.en.interview, estateModel(kase, null, null)).people.find(p => p.id === "w")!;
  assert.equal(first.relationship, messages.en.interview.relationships.wife);
  const later = treeDescription(messages.en.interview, estateModel(kase, "s", null)).people;
  assert.equal(later.length, 1);
  assert.equal(later[0].relationship, messages.en.interview.relationships.mother);
  assert.equal(later[0].label, messages.en.interview.relationships.mother);
});

test("card widths are parameters and every fifty-person box stays reachable", () => {
  const model: EstateModel = { people: many(50).map(p => ({ ...p, personId: p.id, gender: "male", name: null, state: "normal", parentId: null })), placement: {} };
  for (const [width, cardWidth] of [[343, 108], [560, 136]]) {
    const layout = layoutModel(model, width, cardWidth);
    assert.ok([layout.deceased, ...layout.nodes].every(n => n.width === cardWidth && n.height >= 76 && n.x >= 0 && n.x + n.width <= layout.width));
  }
});

test("removal focus follows surviving siblings with the same parent and generation", () => {
  const people: EstateModel["people"] = ["first", "removed", "other-parent", "last"].map(id => ({
    id, personId: id, relationship: "son", gender: "male", name: null, state: "normal",
    parentId: id === "other-parent" ? "b" : "a",
  }));
  const model = { people, placement: {} };
  assert.equal(focusAfterRemoval(model, "removed"), "last");
  assert.equal(focusAfterRemoval(model, "last"), "removed");
  assert.equal(focusAfterRemoval(model, "removed", new Set(["first"])), "first");
  assert.equal(focusAfterRemoval(model, "other-parent"), "root");
});

test("dropEntry resolves a chip at the root, a placeholder and a person from the placement only", () => {
  const model: EstateModel = {
    people: [],
    placement: {
      root: [
        { relationship: "father", link: "parent", blocked: false, gender: "male" },
        { relationship: "son", link: "child", blocked: false, gender: "male" },
        { relationship: "daughter", link: "child", blocked: false, gender: "female" },
      ],
      s: [
        { relationship: "son_of_son", link: "child", blocked: false, gender: "male" },
        { relationship: "daughter_of_son", link: "child", blocked: true, gender: "female" },
      ],
      d: [],
      f: [{ relationship: "brother", link: "child", blocked: false, gender: "male" }, { relationship: "paternal_brother", link: "child", blocked: false, gender: "male" }],
    },
  };
  assert.equal(dropEntry(model, "root", "son")?.relationship, "son");
  assert.equal(dropEntry(model, "root", "father", "parent")?.relationship, "father");
  assert.equal(dropEntry(model, "root", "father", "spouse"), null, "a placeholder narrows by link");
  assert.equal(dropEntry(model, "root", "wife"), null);
  assert.equal(dropEntry(model, "s", "son")?.relationship, "son_of_son");
  assert.equal(dropEntry(model, "s", "daughter")?.relationship, "daughter_of_son");
  assert.equal(dropEntry(model, "d", "son"), null, "a daughter offers nothing");
  assert.equal(dropEntry(model, "f", "son"), null, "two same-gender children are ambiguous");
  assert.equal(dropEntry(model, "s", "father"), null, "a parent chip is not a child");
  assert.equal(dropEntry(model, "ghost", "son"), null);
});

test("treeNeighbour walks the drawn tree: parent, first child, siblings, home and end", () => {
  const person = (id: string, relationship: RelationshipId, parentId: string | null = null) =>
    ({ id, personId: `p-${id}`, relationship, gender: "male" as const, name: null, state: "normal" as const, parentId: parentId && `p-${parentId}` });
  const model: EstateModel = { placement: {}, people: [
    person("w", "wife"), person("b", "brother"), person("s", "son"), person("d", "daughter"),
    person("g", "son_of_son", "b"), person("o", "son_of_brother", "missing"),
  ] };
  const order = ["root", "w", "b", "g", "s", "d", "o"];
  const go = (id: string, key: Parameters<typeof treeNeighbour>[3]) => treeNeighbour(model, order, id, key);
  assert.equal(go("root", "down"), "w");
  assert.equal(go("g", "up"), "b");
  assert.equal(go("b", "down"), "g");
  assert.equal(go("w", "down"), "w", "a leaf has no child");
  assert.equal(go("w", "next"), "b");
  assert.equal(go("b", "next"), "s", "linked children are not root siblings");
  assert.equal(go("o", "next"), "o", "clamped at the last sibling");
  assert.equal(go("w", "prev"), "w", "clamped at the first sibling");
  assert.equal(go("s", "prev"), "b");
  assert.equal(go("o", "up"), "root", "a parent outside the estate falls back to the deceased");
  assert.equal(go("root", "up"), "root");
  assert.equal(go("root", "next"), "root");
  assert.equal(go("root", "prev"), "root");
  assert.equal(go("s", "home"), "root");
  assert.equal(go("w", "end"), "o");
});

test("the tree keeps each unnamed heir's number after another of its relationship is removed", () => {
  const options = { blocked: [], invalid: {}, room: {} };
  const wife = (id: string, number: number) => ({ id, gender: "female" as const, name: null, relationship: "wife" as const, number, edit_options: options });
  const labels = (heirs: Case["heirs"]) => treeDescription(messages.en.interview, estateModel({ ...base, heirs }, null, null)).people.map(p => p.label);
  assert.deepEqual(labels([wife("a", 2), wife("b", 3)]), ["Wife 2", "Wife 3"]);
  assert.deepEqual(labels([wife("b", 3)]), ["Wife"]);
});

test("the tree keeps unnamed heirs' numbers when the group mixes a died-before person with living heirs", () => {
  const options = { blocked: [], invalid: {}, room: {} };
  const son = (id: string, number: number) => ({ id, gender: "male" as const, name: null, relationship: "son" as const, number, edit_options: options });
  const before = { id: "b", gender: "male" as const, relationship: "son" as const, name: null, status: "died_before_or_with" as const, death_order: null, number: 2 };
  const labels = (heirs: Case["heirs"], persons: NonNullable<Case["persons"]>) =>
    treeDescription(messages.en.interview, estateModel({ ...base, heirs, persons }, null, null)).people.map(p => p.label);
  // Sons 1, 2 (died before) and 3; son 1 was removed.
  const shown = labels([son("c", 3)], [before]);
  assert.equal(shown.length, 2);
  assert.ok(shown.some(label => label.startsWith("Son 2")), shown.join("|"));
  assert.ok(shown.some(label => label === "Son 3"), shown.join("|"));
  // Without a stored number on the died-before person the group falls back to position.
  const unnumbered = { ...before, number: undefined };
  const fallback = labels([son("c", 3)], [unnumbered]);
  assert.ok(fallback.every(label => !label.startsWith("Son 3")), fallback.join("|"));
});
