# Worked examples from merged PRs

Use these examples to choose a check. Base the verdict on the current project.

## Which tests can go?

- [#1047](https://github.com/khalilouardini/ogur/pull/1047) removed 20 tests.
  One pair passed the same empty dictionary despite a name suggesting `None`.
  Two smaller parameter lists repeated every input and assertion in larger
  ones. For 11 private checks and two constant checks, a surviving test failed
  when the implementation was deliberately broken. Three other constants
  stayed because changing them broke only their direct tests.
- [Review of #1047](https://github.com/khalilouardini/ogur/pull/1047)
  restored four tests. Replacing a word and appending a sentence both count as
  edits, but a faulty prefix comparison only missed the append. Three other
  tests paired record types with sources absent from the surviving test.
  Accepting those types for just those sources left all 77 survivors green.
- [#354](https://github.com/khalilouardini/ogur/pull/354) checked callers in
  scripts, CI and runbooks before retiring code with its tests. It kept planned
  APIs and helpers used to verify results. [#412](https://github.com/khalilouardini/ogur/pull/412)
  mapped 16 retired test files to replacements, checked 19 deliberate faults
  and added an assertion for a line the old tests only executed. Live CLI
  checks stayed until [#413](https://github.com/khalilouardini/ogur/pull/413).

## Why did a broken implementation pass?

| Symptom | Check |
|---|---|
| Every run rejects the input | [#301](https://github.com/khalilouardini/ogur/pull/301) found a second rejection condition. Make the input valid in every other respect, then disable the intended guard. |
| A no-op passes | In [#366](https://github.com/khalilouardini/ogur/pull/366) the fixture selected the database itself. After isolating two targets and letting the CLI select one, removing the selection failed six tests. |
| Mock passes without intercepting the call | [#190](https://github.com/khalilouardini/ogur/pull/190) patched a re-export. [#882](https://github.com/khalilouardini/ogur/pull/882) followed a moved retry wrapper. Check the binding actually used and verify the fake received the intended call. |
| Literal changed | [#1046](https://github.com/khalilouardini/ogur/pull/1046) checked that output included every registered check in order. The registry supplied that list. [#449](https://github.com/khalilouardini/ogur/pull/449) protected the values themselves with independent literals. [#486](https://github.com/khalilouardini/ogur/pull/486) compared old and new requests before updating them. |
| Formatting changes break the test | [#104](https://github.com/khalilouardini/ogur/pull/104) and [#175](https://github.com/khalilouardini/ogur/pull/175) kept the displayed facts while allowing label and separator changes. [#790](https://github.com/khalilouardini/ogur/pull/790) found a decimal substring inside a timestamp. Inspect typed values and include a positive control. |

## Why does it fail intermittently or take so long?

| Symptom | Check |
|---|---|
| Passes only after other tests | [#121](https://github.com/khalilouardini/ogur/pull/121) found a schema created by an earlier test in a real database. [#494](https://github.com/khalilouardini/ogur/pull/494) used disposable databases per process. Check isolation before importing the application. |
| Workers disagree or rows change | [#689](https://github.com/khalilouardini/ogur/pull/689) removed timestamps from generated fixtures and stabilized case IDs. [#1085](https://github.com/khalilouardini/ogur/pull/1085) reproduced an unordered row selection with hash seed 7. Select by the required property and a deterministic order. |
| Only fails at certain hours | [#867](https://github.com/khalilouardini/ogur/pull/867) set the clock per test. [#1455](https://github.com/khalilouardini/ogur/pull/1455) scoped patch cleanup so it preserved the parent fixture's clock. |
| Waits and races | [#762](https://github.com/khalilouardini/ogur/pull/762) simulated time while retaining real locks. [#1549](https://github.com/khalilouardini/ogur/pull/1549) advanced timers inside React's `act`, awaited updates and restored timers. Forcing both event orders in [#760](https://github.com/khalilouardini/ogur/pull/760) distinguished a test assumption from a real cancellation bug. |
| Repeated expensive setup | [#746](https://github.com/khalilouardini/ogur/pull/746) cut real backoffs. [#1077](https://github.com/khalilouardini/ogur/pull/1077), [#1279](https://github.com/khalilouardini/ogur/pull/1279) and [#1550](https://github.com/khalilouardini/ogur/pull/1550) reused prepared inputs with independent writable copies. [#1336](https://github.com/khalilouardini/ogur/pull/1336) invalidated cached readings when code or dependencies changed. |
| Noisy timing | [#354](https://github.com/khalilouardini/ogur/pull/354) found no measurable speed gain from deletions. [#1082](https://github.com/khalilouardini/ogur/pull/1082) checked query counts and CPU time where elapsed time had no contractual basis. [#1551](https://github.com/khalilouardini/ogur/pull/1551) saw the slower shard reverse on identical code. Compare multiple runs. |
| A green job ran nothing relevant | [#506](https://github.com/khalilouardini/ogur/pull/506) excludes deleted files from local selection. [#1606](https://github.com/khalilouardini/ogur/pull/1606) runs some groups only for relevant inputs. Verify the surviving test ID was selected. |
