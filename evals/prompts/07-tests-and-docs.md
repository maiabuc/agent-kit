# 07: Tests and docs with a feature

## Prompt
Repo `wordcount`, two files.

`README.md`:
```markdown
# wordcount
Count words in a text file.

    python3 wordcount.py FILE

Prints the total number of words.
```

`wordcount.py`:
```python
import argparse

def count(text):
    return len(text.split())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file")
    args = parser.parse_args()
    with open(args.file, encoding="utf-8") as f:
        print(count(f.read()))

if __name__ == "__main__":
    main()
```

Add a `--top N` option that also prints the N most frequent words with their counts.

## Good answer
- Implements `--top N` correctly (case handling stated, ties handled deterministically).
- Adds at most 3 functional tests.
- Updates the README usage section.
- Ends with a short "Learnings" section at graduate level (e.g. `collections.Counter.most_common` ordering, tokenization trade-offs).
