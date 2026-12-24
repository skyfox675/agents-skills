# Spec format

The rules here are fixed. The names in the markup are what the script reads, so keep them exactly.

## IDs

| Level | Shape | Example |
|---|---|---|
| Spec | `<TYPE>-<AREA>-<NNN>` | `FEAT-LOAN-001` |
| Spec, with an optional subarea | `<TYPE>-<AREA>-<SUBAREA>-<NNN>` | `FEAT-LOAN-RENEW-001` |
| Requirement | `<spec>.R<n>` | `FEAT-LOAN-001.R2` |
| Scenario | `<requirement>.S<n>` | `FEAT-LOAN-001.R2.S1` |

- Codes are capital letters and digits, start with a letter, and are 2 to 10 characters long.
- `NNN` is three digits with leading zeros, from `001`. `R` and `S` numbers start at 1 and have no leading zeros.
- The file name is the spec's ID: `specs/FEAT-LOAN-001.html`.

**An ID is permanent once it is on the main branch.** Never renumber it, reuse it or give it a new meaning.

- A new number is one more than the highest ever used: for a spec, in its prefix; for a requirement or scenario, in its parent. Retired ones count.
- Order on the page doesn't have to follow the numbers. A new requirement can sit between R2 and R3 and be R9.
- Same question, new answer: keep the ID and raise the minor version. A different question: retire the ID and add a new one.
- A removed requirement or scenario goes into `retired_ids`. A retired spec keeps its file, with the status `Retired`.
- Keep anything that can change out of the ID: version, status, owner, team, technology.
- If two branches take the same number, the one that merges second takes a new one before merging.

## Codes file

Each project picks its own codes and keeps them in one file, `codes.json`, in the specs folder. The script uses the nearest one at or above the spec. `subareas` is optional, and its keys include the area.

```json
{
  "types": { "FEAT": "Something a member or a librarian can do" },
  "areas": { "LOAN": "Borrowing, renewing and returning books" },
  "subareas": { "LOAN-RENEW": "Keeping a book longer" }
}
```

Adding a code is the owner's decision. Ask first.

## Requirements and scenarios

A **requirement** is one sentence, one rule, in plain words. If it needs "and" to join two rules, it's two requirements. Someone who knows the subject but doesn't write code should understand it. Every requirement has at least one scenario.

A **scenario** is a short title and Gherkin steps.

- Keywords are `Given`, `When`, `Then`, `And` and `But`. Order: any `Given` steps, then `When`, then `Then`. `And` and `But` continue the step before them.
- Every scenario has at least one `When` and one `Then`.
- One scenario shows one behavior. A second `When` after a `Then` means it should be split.
- Use concrete, invented values: "Ana has had the book for 21 days", not "the user is overdue".
- A `Then` is something you could observe. "The system handles it correctly" isn't.
- Don't write scenarios for screens, functions or tables unless the requirement is about them.

### States

Every scenario has exactly one state, in `data-state`.

| State | Color | Meaning |
|---|---|---|
| `settled` | Green | The owner or an approved source says so |
| `assumed` | Yellow | The writer filled a gap. A reason is required |
| `problem` | Red | It contradicts something else, or a serious question is open. A reason is required |

The reason goes in `<p class="state">` and starts with the word, `Assumed:` or `Problem:`, so color is never the only signal. Write it for any reader: "the lending rules don't say", not "you didn't say".

### Markup

```html
<article class="requirement" id="FEAT-LOAN-001.R1">
  <h3><a href="#FEAT-LOAN-001.R1">FEAT-LOAN-001.R1</a></h3>
  <p class="rule">A member can renew a loan once, unless someone else is waiting for the book.</p>

  <section class="scenario" id="FEAT-LOAN-001.R1.S2" data-state="assumed">
    <h4><a href="#FEAT-LOAN-001.R1.S2">S2</a> The loan is already overdue</h4>
    <p class="state">Assumed: the lending rules don't mention overdue loans.</p>
    <ol class="steps">
      <li><b>Given</b> Ben has a book that was due yesterday</li>
      <li><b>When</b> Ben renews the loan</li>
      <li><b>Then</b> the renewal is refused</li>
    </ol>
  </section>
</article>
```

Write the markup plainly: close every tag, including `</li>` and `</p>`, put attribute values in quotes, and use only ordinary text and table elements or simple SVG shapes. `check` refuses the rest, because a browser might read it differently or load something.

## Front matter

YAML inside an HTML comment, as the first thing in the file.

```html
<!--
---
id: "FEAT-LOAN-001"
title: "Renewing a loan"
status: "Draft"
owner: "Lending team"
summary: "When a member may keep a book longer, and for how long."
version: "0.1.0"
change: "First draft."
related: []
retired_ids: []
---
-->
<!doctype html>
```

- Every field is required. Values are double-quoted strings, or one-line lists of them.
- `status` is `Draft`, `Approved`, `Live` or `Retired`.
- `related` lists other spec IDs.
- `-->` in a value would end the comment early, so `check` refuses it. Write `--\u003e`.

## Page order

1. The `<header>`: ID, status and version, then the title and the one-sentence summary. Each sits in an element with `data-field`, and its text matches the front matter.
2. Scenario map, `<section id="map">`. Generated.
3. Contents, `<nav id="contents">`. Generated.
4. Summary, `<section id="summary">`: what this is for and who it's for, in a few sentences.
5. Requirements, `<section id="requirements">`.
6. Open questions, only if there are any. Link the scenario a question decides; a question that no scenario covers yet can stand alone.
7. Any further sections the project wants, such as data or background.
8. Changelog, `<section id="changelog">`: `<table class="changelog">`, newest first, with version, date, what changed and why.

Every section is a direct child of `<main>`, with an `id` and an `<h2>`.

The generated parts sit between `<!-- generated:map -->` and `<!-- /generated:map -->`, and the same for `contents`. Don't edit between them.

## Look, access and safety

The template already does all of this, so copy its `<head>` and leave it alone.

- One file: no JavaScript, outside fonts, outside images or other outside requests. The content security policy is `default-src 'none'; style-src 'unsafe-inline'`.
- Light and dark follow the reader's system through `light-dark()` and custom properties, with a System / Light / Dark switch made from radio buttons and `:has()`. The map takes its colors from the same properties.
- Text contrast is at least 4.5:1 in both modes.
- It works by keyboard, with visible focus, headings in order and a `lang` attribute. Set `lang` to the language you write in.
- Escape all text that goes into the page: `&amp;`, `&lt;`, `&gt;`.
- There is no print mode.

## Versions

`major.minor.patch`, in the front matter and never in the ID. Drafts start at `0.1.0`, and the first approved version is `1.0.0`.

- **Patch:** wording only. Nobody would build or test anything differently.
- **Minor:** a requirement or scenario was added, removed or changed in meaning, or its state changed.
- **Major:** the spec now describes a replacement for what was there.

Every change raises the version by one step, updates `change`, and adds a changelog row on top with the same version. One step is counted from the main branch, so several commits in one pull request are still one step.
