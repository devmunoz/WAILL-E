---
name: tdd
description: Vertical Red-Green-Refactor TDD focused on behavior through public interfaces. Use for features and bug fixes.
---

# Test-Driven Development

Work in vertical **tracer-bullet** slices: one failing test, minimal code to pass, quick refactor while green, repeat.

## Loop

1. **Agree on seams (when non-obvious)**: Identify the public interface(s) to test before writing tests. For small, obvious fixes, proceed directly.
2. **Red**: Write one failing test describing observable behavior. Run it to confirm it fails for the right reason.
3. **Green**: Write the minimal code needed to pass that test. No speculative features.
4. **Refactor**: While tests stay green, clean up duplication or awkward names in the code you touched. Keep changes scoped to the slice.
5. **Repeat**: Add the next behavior test based on what the previous slice revealed.

## Good Tests

- Test **observable behavior** through public interfaces, never private internals.
- Name tests after **what** the system does, not **how** it is implemented.
- Survive internal refactors without test edits.
- Assert against independent expected values (known literals or spec examples), never recomputed by the same logic under test.

## Anti-Patterns

- **Horizontal slicing**: Writing all tests up front before any implementation.
- **Implementation coupling**: Asserting call counts/order on internal collaborators or bypassing the interface to inspect internal state.
- **Tautological assertions**: Recomputing expected output the same way the production code does.

## Mocking

Mock only at **external system boundaries**: network APIs, third-party services, clocks/randomness, or slow I/O when a local fake/test DB is impractical. Never mock your own internal modules.

Design boundaries for testability:
- Inject external dependencies instead of instantiating them internally.
- Prefer narrow, operation-specific boundary interfaces over generic wrappers that require conditional mock logic.
