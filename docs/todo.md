# To-do

## Group Anagrams-style inner order

Automatic tag detection can't tell that Group Anagrams' groups can list their words in any order: the description only says "You can return the answer in any order." It gets `any-order` but not `inner-any-order`, so correct answers with words in a different order inside a group can still fail. Fix options: a way to set tags on bank questions (UI or a list in the repo), or uploading the question with `judging_tags`.

## Better generated inputs

- Guarantees in the description still aren't respected. After the prompt fix (2026-12-23), about half of Two Sum's generated inputs have zero or several valid pairs instead of exactly one, which makes tests that can fail correct solutions. Uniqueness and minimum sizes are fixed by the prompt (duplicates went from 30% to 1% of inputs). Next option: have the LLM write an `is_valid(input)` checker from the constraints, keep it only if every example input passes it, and drop generated inputs that fail it (about 3-6s extra per question).
- Design problems (LRU Cache, Min Stack) get almost no usable generated inputs, because the model passes methods the wrong number of arguments.

## Lost superscripts in scraped text

Constraints like `2 <= nums.length <= 104` really mean 10^4; the superscripts were lost when the bank was scraped. The LLM sees the same text. A fix needs care, since some numbers like 105 are genuinely 105.

## Question browser side panel in the workspace

Make the "← Questions" button open a side panel of questions as small cards you can scroll through without leaving the problem. Open design questions: what each card shows, and which questions appear (everything, a filter such as a topic or difficulty, or user-created playlists).

## Timers and attempt history

- A timer for each question.
- A record of previous attempts (e.g. when, how long, the code, and how many tests passed).
