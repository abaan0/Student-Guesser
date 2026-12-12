import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from student_guesser.data import Dataset, Student, Question, load_dataset, audit, DataError, parse_trait
from student_guesser.engine import Game
from tools.migrate_legacy import extract, migrate

ROOT=Path(__file__).resolve().parents[1]

def dataset():
    questions=tuple(Question(k,k+'?') for k in ['rare','balanced','unknown','third'])
    students=tuple(Student(f'Student {i}',{'rare': i==0, 'balanced': i<4, 'unknown': None, 'third': i%2==0}) for i in range(8))
    return Dataset(questions,students)

LEGACY='''def main():
    character = ""
    if ask_question("Is your character a boy?"):
        if ask_question("Does he wear spectacles?"):
            if ask_question("Is he good at football?"):
                character = "Demo A"
            else:
                character = "Demo B"
        else:
            if ask_question("Is he into Video editing?"):
                character = "Demo A"
            else:
                character = "Demo C"
    else:
        if ask_question("Does she wear spectacles?"):
            character = "Demo D"
    if character:
        print(character)
'''

class EngineTests(unittest.TestCase):
    def test_balanced_question_first(self): self.assertEqual(Game(dataset()).next_question().id,'balanced')
    def test_weights_normalized(self): self.assertAlmostEqual(sum(x.weight for x in Game(dataset()).ranking()),1)
    def test_answer_moves_ranking(self):
        g=Game(dataset()); g.answer('balanced','no'); self.assertFalse(g.ranking()[0].student.traits['balanced'])
    def test_wrong_answer_not_elimination(self):
        g=Game(dataset()); g.answer('balanced','yes'); self.assertEqual(len(g.ranking()),8); self.assertTrue(all(x.weight>0 for x in g.ranking()))
    def test_uncertainty(self):
        a=Game(dataset()); b=Game(dataset()); a.answer('balanced','yes'); b.answer('balanced','probably_yes'); self.assertGreater(a.ranking()[0].weight,b.ranking()[0].weight)
    def test_skip_neutral(self):
        g=Game(dataset()); before=g.ranking(); g.answer('balanced','unknown'); self.assertEqual(before,g.ranking()); self.assertNotEqual(g.next_question().id,'balanced')
    def test_undo(self):
        g=Game(dataset()); before=g.ranking(); g.answer('balanced','no'); g.undo(); self.assertEqual(before,g.ranking())
    def test_reject_undo(self):
        g=Game(dataset()); name=g.ranking()[0].student.name; g.reject(name); self.assertNotIn(name,[x.student.name for x in g.ranking()]); g.undo(); self.assertEqual(len(g.ranking()),8)
    def test_reset(self):
        g=Game(dataset()); g.answer('balanced','no'); g.reject(g.ranking()[0].student.name); g.reset(); self.assertFalse(g.history)
    def test_asked_not_repeated(self):
        g=Game(dataset()); g.answer('balanced','yes'); self.assertNotEqual(g.next_question().id,'balanced')
    def test_unknown_trait_not_false(self):
        q=Question('q','Q?'); d=Dataset((q,),(Student('A',{'q':True}),Student('B',{'q':False}),Student('C',{'q':None}))); g=Game(d); g.answer('q','yes'); self.assertEqual([x.student.name for x in g.ranking()],['A','C','B'])
    def test_no_informative_questions(self):
        q=Question('q','Q?'); g=Game(Dataset((q,),(Student('A',{'q':True}),Student('B',{'q':None})))); self.assertIsNone(g.next_question()); self.assertFalse(g.ready_to_guess())
    def test_reject_everyone(self):
        g=Game(dataset()); [g.reject(s.name) for s in g.dataset.students]; self.assertEqual(g.ranking(),[]); self.assertIsNone(g.next_question()); self.assertFalse(g.ready_to_guess())
    def test_single_candidate(self):
        d=dataset(); g=Game(Dataset(d.questions,d.students[:1])); self.assertTrue(g.ready_to_guess()); self.assertIsNone(g.next_question())
    def test_invalid_duplicate_answer(self):
        g=Game(dataset()); g.answer('balanced','yes'); self.assertRaises(ValueError,g.answer,'balanced','no'); self.assertRaises(ValueError,g.answer,'invalid','yes')
    def test_confidence_gate(self):
        d=load_dataset(ROOT/'data'); g=Game(d); self.assertFalse(g.ready_to_guess()); target=d.students[0];
        for q in d.questions:
            g.answer(q.id,'yes' if target.traits[q.id] else 'no')
        self.assertEqual(g.ranking()[0].student,target); self.assertTrue(g.ready_to_guess())
    def test_demo_every_student(self):
        d=load_dataset(ROOT/'data')
        for target in d.students:
            g=Game(d)
            while (q:=g.next_question()) is not None:
                g.answer(q.id,'yes' if target.traits[q.id] else 'no')
            self.assertEqual(g.ranking()[0].student.name,target.name)
    def test_1000_students(self):
        qs=tuple(Question(f'q{i}',f'Question {i}?') for i in range(10)); d=Dataset(qs,tuple(Student(str(n),{q.id:bool(n & (1<<i)) for i,q in enumerate(qs)}) for n in range(1000))); g=Game(d); target=d.students[753];
        while (q:=g.next_question()) is not None: g.answer(q.id,'yes' if target.traits[q.id] else 'no')
        self.assertEqual(g.ranking()[0].student.name,'753')

class DataTests(unittest.TestCase):
    def test_demo_load(self): self.assertEqual(audit(load_dataset(ROOT/'data'))['known'],48)
    def test_parse_unknown(self): self.assertIsNone(parse_trait('')); self.assertIsNone(parse_trait('?')); self.assertIs(parse_trait('FALSE'),False)
    def test_invalid_value(self): self.assertRaises(DataError,parse_trait,'maybe')
    def test_duplicate_names(self):
        with TemporaryDirectory() as t:
            p=Path(t); (p/'questions.csv').write_text('id,question\nx,Question?\n'); (p/'students.csv').write_text('name,x\nA,Yes\na,No\n'); self.assertRaises(DataError,load_dataset,p)
    def test_mismatched_question_column(self):
        with TemporaryDirectory() as t:
            p=Path(t); (p/'questions.csv').write_text('id,question\nx,Question?\n'); (p/'students.csv').write_text('name,y\nA,Yes\n'); self.assertRaises(DataError,load_dataset,p)
    def test_identical_profiles(self):
        q=Question('x','X?'); d=Dataset((q,),(Student('A',{'x':True}),Student('B',{'x':True}))); self.assertEqual(audit(d)['identical'],[['A','B']])

class MigrationTests(unittest.TestCase):
    def test_extract_deduplicates_and_excludes_unlisted(self):
        ids,people,review,counts=extract(LEGACY); self.assertEqual(len(people),4); self.assertEqual(counts['named_paths'],5); self.assertNotIn('gender',ids); self.assertEqual(counts['excluded_question_wordings'],1)
    def test_ambiguous_and_missing_traits(self):
        _,people,review,_=extract(LEGACY); self.assertEqual(people['Demo A']['glasses'],''); self.assertEqual(people['Demo A']['football'],''); self.assertIn(['Demo A','glasses','contradictory'],review); self.assertEqual(people['Demo B']['football'],'No'); self.assertEqual(people['Demo D']['glasses'],'Yes')
    def test_write_and_refuse_overwrite(self):
        with TemporaryDirectory() as t:
            out=Path(t)/'private'; stats=migrate(LEGACY,out); self.assertEqual(stats['students'],4); self.assertEqual(len(load_dataset(out).students),4); self.assertTrue((out/'review.csv').exists()); self.assertRaises(FileExistsError,migrate,LEGACY,out)
    def test_no_execution(self):
        _,people,_,_=extract('raise RuntimeError("never execute")\n'+LEGACY); self.assertEqual(len(people),4)
    def test_unrecognized_source(self): self.assertRaises(ValueError,extract,'print("hello")')

if __name__=='__main__': unittest.main()
