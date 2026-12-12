"""CSV schema and validation. Empty cells are unknown, not No."""
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
import csv
import re

@dataclass(frozen=True)
class Question:
    id: str
    text: str

@dataclass(frozen=True)
class Student:
    name: str
    traits: Mapping[str, bool | None]

@dataclass(frozen=True)
class Dataset:
    questions: tuple[Question, ...]
    students: tuple[Student, ...]

class DataError(ValueError):
    pass

def read_csv(path):
    try:
        with Path(path).open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames or []
            if not headers or any(not h for h in headers) or len(set(headers)) != len(headers):
                raise DataError(f'{path}: missing or duplicate column headers')
            rows = []
            for i, row in enumerate(reader, 2):
                if None in row or any(v is None for v in row.values()):
                    raise DataError(f'{path}: row {i} has an incorrect number of columns')
                if any(v.strip() for v in row.values()):
                    rows.append((i, {k: v.strip() for k, v in row.items()}))
            return headers, rows
    except (OSError, UnicodeError, csv.Error) as exc:
        raise DataError(f'Cannot read {path}: {exc}') from exc

def parse_trait(value):
    value = value.strip().casefold()
    if value in ('yes', 'y', 'true', '1'): return True
    if value in ('no', 'n', 'false', '0'): return False
    if value in ('', '?', 'unknown', 'unsure'): return None
    raise DataError(f'Invalid trait {value!r}; use Yes, No or blank')

def load_dataset(directory):
    directory = Path(directory)
    headers, rows = read_csv(directory / 'questions.csv')
    if headers != ['id', 'question']:
        raise DataError('questions.csv must have headers id,question')
    questions = []
    seen = set()
    texts = set()
    for i, row in rows:
        ident, label = row['id'], row['question']
        if not re.fullmatch(r'[a-z][a-z0-9_]*', ident) or ident == 'name':
            raise DataError(f'Question row {i}: invalid id {ident!r}')
        if ident in seen or not label or label.casefold() in texts:
            raise DataError(f'Question row {i}: duplicate id/text or empty question')
        seen.add(ident); texts.add(label.casefold()); questions.append(Question(ident, label))
    if not questions: raise DataError('At least one question is required')
    headers, rows = read_csv(directory / 'students.csv')
    if 'name' not in headers or set(headers) != {'name', *seen}:
        raise DataError('students.csv must contain name and exactly the question IDs in questions.csv')
    students = []; names = set()
    for i, row in rows:
        name = row['name']
        if not name or name.casefold() in names:
            raise DataError(f'Student row {i}: missing or duplicate name')
        names.add(name.casefold())
        try: traits = {q.id: parse_trait(row[q.id]) for q in questions}
        except DataError as exc: raise DataError(f'Student row {i}: {exc}') from exc
        students.append(Student(name, traits))
    if not students: raise DataError('At least one student is required')
    return Dataset(tuple(questions), tuple(students))

def audit(dataset):
    groups = {}
    for s in dataset.students:
        signature = tuple(s.traits.get(q.id) for q in dataset.questions)
        groups.setdefault(signature, []).append(s.name)
    known = sum(v is not None for s in dataset.students for v in s.traits.values())
    total = len(dataset.students) * len(dataset.questions)
    return {'students': len(dataset.students), 'questions': len(dataset.questions),
            'known': known, 'total': total,
            'identical': [names for names in groups.values() if len(names) > 1],
            'sparse': [s.name for s in dataset.students if sum(v is not None for v in s.traits.values()) < 3]}
