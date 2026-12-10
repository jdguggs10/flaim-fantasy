# Evaluation

Run from the repository root with Python 3.9 or newer and `jsonschema` installed.

```sh
python3 -m pip install jsonschema
python3 community/waiver-claim-planner/replay.py
```

The offline replay loads the saved skill and validates the synthetic Flaim tool inputs and outputs against the checked-in schemas. It covers a shared-drop conflict with a budget overrun, a zero balance, and unknown availability in a partial inventory.

For a chat evaluation, install the skill as described in the [community README](../README.md). Use `replay.py --emit conflict`, `--emit zero`, or `--emit partial` to get a fresh chat prompt and synthetic tool exchanges. Compare the answer to the emitted expected behavior after the run. The offline test does not grade a chat response.
