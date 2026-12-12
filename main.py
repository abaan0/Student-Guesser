"""Launch the desktop app; use --audit to check the data without opening it."""
import argparse
from pathlib import Path
from student_guesser.data import load_dataset, audit, DataError

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser(description='Student Guesser v2')
    parser.add_argument('--demo', action='store_true', help='Use fictional sample data')
    parser.add_argument('--data-dir', type=Path, help='Use another local CSV directory')
    parser.add_argument('--audit', action='store_true', help='Inspect dataset coverage')
    parser.add_argument('--cli', action='store_true', help='Play in a terminal')
    args = parser.parse_args()
    if args.demo and args.data_dir: parser.error('--demo and --data-dir are mutually exclusive')
    private = ROOT / 'private'
    directory = args.data_dir or (ROOT/'data' if args.demo or not private.exists() else private)
    demo = directory.resolve() == (ROOT/'data').resolve()
    try: dataset = load_dataset(directory)
    except DataError as exc: parser.exit(2, f'Data error: {exc}\n')
    if args.audit:
        stats = audit(dataset)
        print('FICTIONAL DEMO DATA' if demo else 'LOCAL DATASET')
        print(f"{stats['students']} students, {stats['questions']} questions, {stats['known']}/{stats['total']} known traits")
        print(f"Identical profiles: {len(stats['identical'])}; profiles with fewer than 3 known traits: {len(stats['sparse'])}")
        for group in stats['identical']: print('Indistinguishable:', ', '.join(group))
        return 0
    if args.cli:
        from student_guesser.cli import play
        play(dataset, demo); return 0
    try:
        from student_guesser.ui import launch
        launch(dataset, demo)
    except ImportError:
        parser.exit(2, 'Tkinter unavailable. Run python main.py --cli instead.\n')
    return 0

if __name__ == '__main__': raise SystemExit(main())
