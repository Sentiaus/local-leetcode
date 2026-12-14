# To-do

## Question tags for judging rules

Let a question carry tags that turn on specific comparison rules, instead of guessing from the description.

- `inner-any-order`: ignore the order inside nested lists too (e.g. Group Anagrams). Today only the outer list is relaxed, so correct Group Anagrams answers can fail.
- `any-order`: replace the current "any order" phrase detection in the description, which can miss questions that word it differently.

Tags should be settable on bank questions and in uploaded question files.

## Better generated inputs

- Check generated inputs against the problem's constraints before keeping them. Two Sum runs produced inputs with no valid answer (`nums = [5], target = 5`) and with more than one valid answer, which make tests that fail correct solutions.
- Design problems (LRU Cache, Min Stack) get almost no usable generated inputs, because the model passes methods the wrong number of arguments.
