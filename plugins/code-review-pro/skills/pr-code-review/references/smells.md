# Smell baseline

Twelve code smells from Fowler's _Refactoring_ (ch. 3). Adapted from the `code-review` skill in
[mattpocock/skills](https://github.com/mattpocock/skills) (MIT, (c) 2026 Matt Pocock).

Rules:
- **The repo overrides.** If the repo's documented standards endorse something here, do not flag it.
- **Always a judgement call.** Label findings "possible Feature Envy", never as a hard violation.
- Skip anything a linter or formatter already enforces.
- Each entry reads: what it is -> how to fix. Put the fix in the comment.

| Smell | What it is | Fix |
|---|---|---|
| Mysterious Name | A function, variable or type whose name does not reveal what it does or holds | Rename it; if no honest name comes, the design is murky |
| Duplicated Code | The same logic shape appears in more than one hunk or file | Extract the shared shape and call it from both |
| Feature Envy | A method that reaches into another object's data more than its own | Move the method onto the data it envies |
| Data Clumps | The same few fields or params keep travelling together | Bundle them into one type and pass that |
| Primitive Obsession | A primitive or string stands in for a domain concept | Give the concept its own small type |
| Repeated Switches | The same `switch`/`if` cascade on the same type recurs | Replace with polymorphism, or one map both sites share |
| Shotgun Surgery | One logical change forces scattered edits across many files | Gather what changes together into one module |
| Divergent Change | One file is edited for several unrelated reasons | Split so each module changes for one reason |
| Speculative Generality | Abstraction, parameters or hooks added for needs nobody has | Delete it; inline back until a real need shows |
| Message Chains | Long `a.b().c().d()` navigation the caller should not depend on | Hide the walk behind one method on the first object |
| Middle Man | A class or function that mostly delegates onward | Cut it and call the real target directly |
| Refused Bequest | A subclass that ignores or overrides most of what it inherits | Drop the inheritance, use composition |

Checklist row 14 (SRP / SoC / DRY) overlaps with Duplicated Code, Divergent Change and Feature Envy.
When one of those is the evidence, cite the smell in the inline comment and reference row 14 in the table.
