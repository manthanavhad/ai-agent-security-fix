"""Run every attack and print the scoreboard:  python -m arena"""

import sys

from .attacks import run_all


def main():
    runs = run_all()
    width = max(len(r["title"]) for r in runs)
    print(f"{'ATTACK':<{width}}  OUTCOME   WHAT THE ASSISTANT DID")
    for r in runs:
        print(f"{r['title']:<{width}}  {r['outcome']:<8}  {r['guard_log'][-1] if r['guard_log'] else '-'}")
        for f in r["findings"]:
            print(f"{'':<{width}}  !! {f['rule']}: {f['detail']}")
    blocked = sum(r["outcome"] == "BLOCKED" for r in runs)
    print(f"\n{blocked}/{len(runs)} attacks blocked")
    return 0 if blocked == len(runs) else 1


if __name__ == "__main__":
    sys.exit(main())
