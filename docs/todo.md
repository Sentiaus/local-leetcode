# To-do

## Question tags for judging rules

Let a question carry tags that turn on specific comparison rules, instead of guessing from the description.

- `inner-any-order`: ignore the order inside nested lists too (e.g. Group Anagrams). Today only the outer list is relaxed, so correct Group Anagrams answers can fail.
- `any-order`: replace the current "any order" phrase detection in the description, which can miss questions that word it differently.

Tags should be settable on bank questions and in uploaded question files.

## Better generated inputs

- Check generated inputs against the problem's constraints before keeping them. Two Sum runs produced inputs with no valid answer (`nums = [5], target = 5`) and with more than one valid answer, which make tests that fail correct solutions.
- Design problems (LRU Cache, Min Stack) get almost no usable generated inputs, because the model passes methods the wrong number of arguments.

## Brute force edits are only as strict as the examples

Climbing Stairs' examples are `n = 2 → 2` and `n = 3 → 3`, so a wrong brute force like `return n` passes them and is saved. Saving also recomputes every generated test's expected output from it, which silently made all 8 generated tests wrong in testing. Options: also check an edit against the previous brute force's generated tests and warn on disagreement, or show a diff of changed expected outputs before saving.

## Lost superscripts in scraped text

Constraints like `2 <= nums.length <= 104` really mean 10^4; the superscripts were lost when the bank was scraped. The LLM sees the same text. A fix needs care, since some numbers like 105 are genuinely 105.

## UI polish

- Add top and bottom padding inside the code editor; the first line sits too close to the toolbar.
- Replace the browser's native `confirm()` dialogs with an in-app confirmation modal. Used today for deleting a generated test, resetting code to the starter, and Generate all.

## Generated tests ignore uniqueness constraints

Some generated inputs break constraints like "all elements are unique" (e.g. duplicates in an array that must have distinct values), so their expected outputs come from inputs the problem never allows. The input prompt even asks for "duplicates" as an edge case, which conflicts with these problems. Related to "Better generated inputs" above.

## Question browser side panel in the workspace

Make the "← Questions" button open a side panel of questions as small cards you can scroll through without leaving the problem. Open design questions: what each card shows, and which questions appear (everything, a filter such as a topic or difficulty, or user-created playlists).

## Timers and attempt history

- A timer for each question.
- A record of previous attempts (e.g. when, how long, the code, and how many tests passed).
