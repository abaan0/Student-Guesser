"""Dynamic information gain and soft matching; no hardcoded student branches."""
from dataclasses import dataclass
import math
from .data import Dataset, Question, Student

ANSWERS = {'yes': 0.92, 'probably_yes': 0.72, 'unknown': 0.5,
           'probably_no': 0.28, 'no': 0.08}

@dataclass(frozen=True)
class Ranked:
    student: Student
    weight: float
    known_answers: int

@dataclass(frozen=True)
class Action:
    kind: str
    key: str
    value: str = ''

def entropy(p):
    if p <= 0 or p >= 1: return 0.0
    return -p * math.log2(p) - (1-p) * math.log2(1-p)

def likelihood(trait, answer):
    if trait is None: return 0.5
    return ANSWERS[answer] if trait else 1-ANSWERS[answer]

class Game:
    def __init__(self, dataset: Dataset):
        self.dataset = dataset
        self.history: list[Action] = []
        self.question_ids = {q.id for q in dataset.questions}
        self.names = {s.name for s in dataset.students}

    @property
    def answers(self):
        return {a.key: a.value for a in self.history if a.kind == 'answer'}

    @property
    def rejected(self):
        return {a.key for a in self.history if a.kind == 'reject'}

    def answer(self, question_id, answer):
        if question_id not in self.question_ids or answer not in ANSWERS:
            raise ValueError('Invalid question or answer')
        if question_id in self.answers: raise ValueError('Question already answered')
        self.history.append(Action('answer', question_id, answer))

    def reject(self, name):
        if name not in self.names or name in self.rejected:
            raise ValueError('Invalid guess')
        self.history.append(Action('reject', name))

    def undo(self):
        return self.history.pop() if self.history else None

    def reset(self): self.history.clear()

    def ranking(self):
        answers = [(k,v) for k,v in self.answers.items() if v != 'unknown']
        logs = []
        for s in self.dataset.students:
            if s.name in self.rejected: continue
            log = sum(math.log(likelihood(s.traits.get(k), v)) for k,v in answers)
            known = sum(s.traits.get(k) is not None for k,v in answers)
            logs.append((s, log, known))
        if not logs: return []
        highest = max(log for _,log,_ in logs)
        weights = [math.exp(log-highest) for _,log,_ in logs]
        total = sum(weights)
        result = [Ranked(s, w/total, known) for (s,_,known),w in zip(logs,weights)]
        return sorted(result, key=lambda r: (-r.weight, -r.known_answers, r.student.name.casefold()))

    def question_gain(self, question: Question, ranked=None):
        """Expected information from a binary answer, weighted by current matches.
        Unknown traits predict a coin flip and contribute no individual information.
        A 0.92/0.08 model allows occasional incorrect answers.
        """
        if ranked is None: ranked = self.ranking()
        if not ranked: return 0.0
        # Require at least two opposing documented traits. Don't ask questions
        # solely to distinguish a known value from an unrecorded value.
        traits = [r.student.traits.get(question.id) for r in ranked]
        if True not in traits or False not in traits: return 0.0
        ps = [0.92 if t is True else 0.08 if t is False else 0.5 for t in traits]
        mean = sum(r.weight*p for r,p in zip(ranked,ps))
        return max(0.0, entropy(mean)-sum(r.weight*entropy(p) for r,p in zip(ranked,ps)))

    def next_question(self):
        ranked = self.ranking()
        if len(ranked) < 2: return None
        asked = self.answers
        options = [(self.question_gain(q, ranked), q) for q in self.dataset.questions if q.id not in asked]
        if not options: return None
        gain,q = max(options, key=lambda item: item[0])
        return q if gain > 1e-8 else None

    def ready_to_guess(self):
        ranked = self.ranking()
        if not ranked: return False
        if len(ranked) == 1: return True
        top, second = ranked[:2]
        return top.known_answers >= 3 and top.weight >= 0.8 and top.weight >= 3 * second.weight
