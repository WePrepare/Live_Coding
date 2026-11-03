# M07 — Live Coding · frontend

The coding screen: a Monaco editor, a test panel that streams results, and the
interviewer beside it. It looks like the platform shell because it **is styled
only with the shell's tokens** (`src/ui/theme.css` imports the shell's
`theme.css`; there is no palette here). The editor's colours are read from the
same tokens too. It imports the newest shell design, the `run/Platform_Shell`
worktree (light by default, black dark mode with mint green); when that branch
merges, change the one import line in `src/ui/theme.css`.

```bash
npm install
npm run dev        # http://localhost:5207   (page)
                   # http://localhost:5207/?demo=interview   (the mock-interview embed)
npm test           # autosave + run streaming
npm run typecheck
```

## What this slice is

The screen, on a **mock judge**. JavaScript really runs (in a throwaway Worker
with a 2 s kill); every other language reports "no sandbox connected" and the
code is kept — the same state FR-7.17 needs when the real sandbox is down.
Everything behind `Judge` (`src/types.ts`) is replaced by the real backend
later; the screen does not change.

Not here yet: the sandbox, the coding trace, paste detection, complexity
estimates, replay, shell wiring (`/code` route + rail item).

## Inside the interview room (built; dormant until a coding question can be asked)

The coding workspace is **not a drawer or another tab**, and **the student cannot open it**: it appears only when the
panel asks a question that is itself a coding question (the open turn's own `modality` is `coding`). It then takes the
answer box's place on the same screen. The panel's talking avatars and the conversation stay where they are, the
original problem stays pinned above the editor for the whole round (follow-ups come and go in the "Current question"
card), and **Send to the panel** posts the code as the answer, fenced with its language, so the panel carries on as for
any answer. Checked against the real M06 backend with the round forced to coding in the browser (a test setup): the
code appeared in the conversation and the second panelist asked a follow-up about it.

**It cannot open in a real session today, on purpose.** M05's bank has no coding questions and M06 asks it for verbal
ones only, so a "coding round" would ask a behavioural question and hand the candidate an editor. An earlier version
gated on the round and let exactly that happen (caught in review: an editor next to "tell me about a time…"). The
planner therefore still **drops** coding rounds ("isn't built yet"); the segment keeps its `modality` so the day coding
questions exist it is recognisable. To switch it on: (1) coding items in M05 (`modality: coding`), (2) M06 asks for
`modality_allowed: ["coding"]` for a coding round, (3) `SERVABLE_MODALITIES` in `planner.py` gains `coding`.

The student's own **Code** button is what it always was, a plain code box.

Two layout bugs in M06's room were fixed on the way (both latent, exposed by a tall editor): the sticky "Current
question" card slid over the sticky avatar tiles, and the status strip's title spilled over "Question n of about N" on
windows narrower than ~1450px (the progress dots and round chip now show only from 1500px).

Wiring (M06 owns it): `Mock_Interview_Engine/.../src/coding.ts`, the swap in `components/InterviewStage.tsx`, and in
`vite.config.ts` the `@ai/m07` alias, `dedupe: ["react", "react-dom"]`, and an `@source` line for M07 in `theme.css`.
**Still to add to the shell (not touched):** the same alias in `MODULE_SRC`, `resolve.dedupe`, and an `@source` line for
M07 in its `theme.css` (without it M07's classes are not built and the editor collapses to its toolbar). A spoken
question has no tests, so the editor has no Run button; M06 turns the mic off in code mode, so thinking aloud while
coding is not captured yet.

## AI-assisted coding: a separate mode

Only some companies interview that way, so **the assistant exists only when the round's mode is `ai_assisted`**
(`CodingRequest.mode`, set from the plan segment's `ai_assisted`, which defaults to false). In a standard round
there is no panel, no mention of AI and no assist events; in an assisted round the screen says plainly that the round
allows it and the interviewer can see how it is used. Editor autocomplete stays off in both.

What is assessed is how the candidate uses it, not whether. The assistant's pattern here is a scripted stand-in
behind `Assistant` (a real model replaces it without the screen changing); it gives plausible code with a planted
bug the first time and corrects itself when pushed back. The host gets events (`assist_prompt`, `assist_reply` with
a `flawed` flag the candidate never sees, `assist_accept`, `assist_dismiss`) and `summariseAssist(events)` turns them
into signals: prompts, accepted, accepted-without-running, accepted-a-flawed-reply, shipped-it-unchanged, pushed-back.

**Not decided yet: who selects AI-assisted for a round** (a company's interview style from M15, a setup option, or
M02's plan). Until that is wired nothing sets `ai_assisted` on a real plan.

## The DSA route map (practice progression)

`/?view=roadmap`. A Google-Maps-style route map of the whole of DSA: 36 topics on six routes (Foundations, Linear
structures, Search and sort, Trees, Graphs, Paradigms) and 602 concepts inside them (`src/concepts.ts`, each basic, core
or advanced). A route opens once Complexity is covered; inside a route each stop follows the one before. A stop is covered
when every basic and core concept is done AND its mini interview scored 0.6 or better (advanced concepts never hold the
next stop shut); the interview opens after 3 concepts are done. The programme switch (B.Tech CSE 2023 or CSE AI 2022)
changes the "in your syllabus" marker, the semester and the syllabus lines, which come from the Amrita course text
(`src/stopDetail.ts`; `src/syllabus.ts` is generated from the M04 curricula). Each stop also lists a five-problem practice
set and what its mini interview asks. Progress belongs to the host (`Progress`); the standalone page keeps it in
localStorage. Practise and Mini interview are hooks (`onPractise`, `onInterview`): the question bank (M05) and the focused
M06 session behind them are not built.

## Using it from the mock interview (M06): the drawer variant

One component, two layouts. M06's interviewer decides it wants to question the
candidate on code, builds a `CodingRequest`, and opens the drawer beside the
conversation:

```tsx
import { LiveCodingDrawer, type CodingEvent, type LiveCodingHandle } from "@ai/m07";

const [coding, setCoding] = useState<CodingRequest | null>(null);
const buffer = useRef<LiveCodingHandle>(null);

// when the interviewer's stream says "ask for code":
setCoding({ question, language: "python", origin: "interviewer",
            reason: "You said a hash map would do — show me.", timeBudgetSec: 600 });

<LiveCodingDrawer
  open={coding !== null}
  request={coding}
  onClose={() => setCoding(null)}
  handleRef={buffer}
  onEvent={(e: CodingEvent) => interviewer.tell(e)}   // opened · language · buffer · run · submit
/>;
```

- **What the interviewer hears:** `onEvent` — `buffer` is debounced to 1.5 s so
  a typing candidate never floods the stream; `run` carries pass counts only.
- **What it can read on demand:** `buffer.current.getBuffer()` → the live code
  (FR-7.16: "the interviewer can reference the live buffer in its questions").
- **What it must never get:** the hidden tests' contents. The screen only ever
  shows a count, and the judge returns counts for them.
- Closing the drawer keeps the buffer (and it is autosaved either way).

M06 side still to do: a `coding_request` event on its stream, a decision rule
for when the interviewer asks, and mounting the drawer in `InterviewStage`.
That belongs in M06's plan; nothing in M06 was changed.

## Decisions worth knowing

- Autocomplete, hover and snippets are **off** — an IDE's help would make a
  candidate look better than they are and corrupt the trace (spec §6.1).
- The editor is **never locked** while tests run.
- Monaco loads from a CDN; if it has not loaded in 8 s the screen falls back to
  a textarea that still runs tests (FR-7.2). Self-hosting Monaco is a later call.
- `@ai/core` is aliased as source from `../../../Platform_Core`, as the shell does.
