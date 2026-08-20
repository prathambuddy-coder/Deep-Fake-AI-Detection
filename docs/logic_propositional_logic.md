# Part 1 — Propositional Logic (Yash's Module)

## 1. Why Propositional Logic Applies Here

The metadata-validation stage of the pipeline needs to make a binary
decision — **accept the file for further processing, or flag it** —
based on several independent conditions about the file. This is a
textbook use case for propositional logic: each condition is a
proposition with a truth value, and the final decision is a compound
proposition built from AND / OR / NOT.

## 2. Propositions

We define three propositions about an uploaded file:

| Symbol | Proposition                          | Evaluated by            |
|--------|---------------------------------------|--------------------------|
| P      | "The file type is valid"              | `check_file_type()`     |
| Q      | "The file size is within limits"      | `check_file_size()`     |
| R      | "Metadata is available for the file"  | `check_metadata()`      |

Each proposition is **True** or **False** for a given file — never
both, never neither (Law of the Excluded Middle).

## 3. Logical Operators Used

- **AND (∧)** — all conditions must hold for the file to pass.
- **OR (∨)** — used in the negated/failure form to express "any one
  condition failing is enough to flag the file."
- **NOT (¬)** — negation of a proposition, used to express failure
  conditions.

## 4. The Decision Rule

```
Overall = P ∧ Q ∧ R                 → PASS
¬Overall = ¬P ∨ ¬Q ∨ ¬R             → FLAG
```

This is an application of **De Morgan's Law**:

```
¬(P ∧ Q ∧ R)  ≡  ¬P ∨ ¬Q ∨ ¬R
```

In plain terms: the only way for the compound proposition to be true
is if every individual proposition is true. The moment any one is
false, the negated OR form is satisfied and the file is flagged.

## 5. Truth Table

| P | Q | R | P ∧ Q ∧ R | Verdict |
|---|---|---|-----------|---------|
| T | T | T | T         | PASS    |
| T | T | F | F         | FLAG    |
| T | F | T | F         | FLAG    |
| T | F | F | F         | FLAG    |
| F | T | T | F         | FLAG    |
| F | T | F | F         | FLAG    |
| F | F | T | F         | FLAG    |
| F | F | F | F         | FLAG    |

Only the first row (all propositions true) yields PASS — this is
exactly the truth table for logical conjunction (AND) over three
variables, and it's what `apply_rules()` implements directly.

## 6. Mapping to Code

| Math concept        | Code                                  |
|----------------------|----------------------------------------|
| Proposition P        | `check_file_type(metadata)` → bool    |
| Proposition Q        | `check_file_size(metadata)` → bool    |
| Proposition R        | `check_metadata(metadata)` → bool     |
| P ∧ Q ∧ R             | `p and q and r` in `apply_rules()`    |
| Verdict PASS/FLAG    | `"PASS" if overall else "FLAG"`       |

## 7. Test Coverage

`test_logic.py` verifies the truth table is respected in code,
including:
- All-true case → PASS
- Single false proposition (each of P, Q, R independently) → FLAG
- Missing file (R is False) → FLAG
- Mixed truth-value combination → FLAG

This confirms the implementation is a faithful realization of the
propositional logic rule defined above, not just an approximation of it.
