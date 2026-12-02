"""Record one expo visit into the peer feedback file, one question at a time.

Session 2 slide 4 puts level 4 at "Someone outside the team used it, feedback is
logged". This appends a row to ``output/Session2/showcase/peer-feedback.csv``
between visitors. It asks for no name and stores none.

    python scripts/log_feedback.py          # record one visit
    python scripts/log_feedback.py --list   # show what has been recorded

Press Ctrl-C at any prompt to abandon the row; nothing is written until the last
answer is given.
"""
import argparse
import csv
from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FEEDBACK = ROOT / 'output/Session2/showcase/peer-feedback.csv'

QUESTIONS = (
    ('task', 'What did you ask the visitor to do?'),
    ('observed_action', 'What did they actually do?'),
    ('visitor_words', 'Their own words, as close as you can:'),
    ('accepted_swap_and_reason', 'Did they accept the swap, and why or why not?'),
    ('implication', 'What does that tell us?'),
    ('change_to_test', 'What change would you test because of it?'),
    ('retest_result', 'Retest result, if you ran one (leave empty if not):'),
)


COLUMNS = ('anonymous_session', 'task', 'observed_action', 'visitor_words',
           'accepted_swap_and_reason', 'implication', 'change_to_test', 'retest_result')


def ensure(path=FEEDBACK):
    """Create the file with its header when it does not exist. Returns the path."""
    path = Path(path)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('w', newline='', encoding='utf-8') as handle:
            csv.writer(handle).writerow(COLUMNS)
    return path


def read_rows(path=FEEDBACK):
    """Recorded visits, in file order."""
    with ensure(path).open(newline='', encoding='utf-8') as handle:
        return list(csv.DictReader(handle))


def fieldnames(path=FEEDBACK):
    """Column names of the feedback file, read from its header."""
    with ensure(path).open(newline='', encoding='utf-8') as handle:
        return next(csv.reader(handle))


def next_session_id(rows):
    """The anonymous session label for the next visit, counting from one."""
    return f'visit-{len(rows) + 1:02d}'


def ask(questions=QUESTIONS, prompt=input, out=sys.stdout):
    """One answer per question, as a dictionary."""
    answers = {}
    for key, question in questions:
        print(question, file=out)
        answers[key] = prompt('  > ').strip()
    return answers


def append(answers, path=FEEDBACK, session_id=None, now=None):
    """Append one visit and return the row that was written."""
    path = ensure(path)
    rows = read_rows(path)
    row = {name: '' for name in fieldnames(path)}
    row.update(answers)
    row['anonymous_session'] = session_id or next_session_id(rows)
    stamp = (now or datetime.now()).strftime('%Y-%m-%d %H:%M')
    row['task'] = f"{stamp} — {row['task']}" if row['task'] else stamp
    with path.open('a', newline='', encoding='utf-8') as handle:
        csv.DictWriter(handle, fieldnames=fieldnames(path)).writerow(row)
    return row


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--list', action='store_true', help='show the recorded visits and stop')
    parser.add_argument('--file', default=FEEDBACK, help='feedback file to append to')
    args = parser.parse_args(argv)

    rows = read_rows(args.file)
    if args.list:
        print(f'{len(rows)} visit(s) recorded in {Path(args.file).name}')
        for row in rows:
            print(f"\n{row['anonymous_session']}: {row['task']}")
            print(f"  did: {row['observed_action']}")
            print(f"  said: {row['visitor_words']}")
            print(f"  change to test: {row['change_to_test']}")
        return 0

    print(f'Recording {next_session_id(rows)}. No name is asked for or stored.\n')
    try:
        answers = ask()
    except (KeyboardInterrupt, EOFError):
        print('\nAbandoned. Nothing was written.', file=sys.stderr)
        return 1
    row = append(answers, args.file)
    print(f"\nWrote {row['anonymous_session']}. Commit the file after the session.")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
