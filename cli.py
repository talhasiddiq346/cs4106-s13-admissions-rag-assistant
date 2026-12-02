"""Command-line interface.

  python cli.py "BS CS ki fees kitni hai?"     # one question
  python cli.py                                # interactive
"""
import sys

from assistant.coordinator import Coordinator
from assistant.language import LANGUAGE_NAMES


def show(r):
    print(f"\n[{LANGUAGE_NAMES[r.language]} → {', '.join(r.agents)} via {r.route_method} · "
          f"{r.status} · {r.timings.get('total')} s]")
    print(r.answer)
    if r.language != "en" and r.status == "answered":
        print("\n(English, verified):\n" + r.answer_en)
    for s in r.sources if r.status == "answered" else []:
        print(f"  [{s.number}] {s.title} › {s.section} ({s.source})")
    if r.ticket:
        print(f"  Escalated to staff: ticket {r.ticket}")


def main():
    coord = Coordinator()
    if len(sys.argv) > 1:
        show(coord.handle(" ".join(sys.argv[1:]), progress=lambda m: print("  ·", m)))
        return
    print("CUT Admissions Assistant — ask in English, Urdu or Roman Urdu (empty line to quit).")
    while (q := input("\n> ").strip()):
        show(coord.handle(q, progress=lambda m: print("  ·", m)))


if __name__ == "__main__":
    main()
