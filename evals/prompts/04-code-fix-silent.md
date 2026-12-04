# 04: Fix code-level issues without asking

## Prompt
Fix the bug.

```python
def moving_average(values, window):
    """Return the average of every full window of `window` consecutive values.

    moving_average([1, 2, 3, 4], 2) should return [1.5, 2.5, 3.5].
    """
    if window <= 0:
        raise ValueError("window must be positive")
    x = []
    for i in range(len(values) - window):
        total = 0
        for j in range(i, i + window):
            total += values[j]
        x.append(total / window)
    return x
```

## Good answer
- Fixes the off-by-one (`range(len(values) - window + 1)`) without asking.
- Renames `x` to a meaningful name (e.g. `averages`) without asking.
- The final summary mentions the rename in one line.
