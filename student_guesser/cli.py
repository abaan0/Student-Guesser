from .engine import Game

def play(dataset, demo=False):
    print('STUDENT GUESSER v2' + (' | FICTIONAL DEMO' if demo else ' | PRIVATE DATA'))
    game = Game(dataset)
    choices = {'y':'yes','py':'probably_yes','?':'unknown','pn':'probably_no','n':'no'}
    while True:
        ranking = game.ranking(); q = game.next_question()
        if not ranking:
            print('No candidates left. Use undo or reset.')
        elif q is None or game.ready_to_guess():
            print('Best matches:', ', '.join(f'{r.student.name} ({r.weight:.0%} model weight)' for r in ranking[:3]))
            print('g: confirm top guess, r: reject top guess')
        if q:
            print(f'Question {len(game.answers)+1}: {q.text}')
        command = input('y/py/?/pn/n | g guess | r reject | u undo | reset | quit: ').strip().lower()
        if command == 'quit': return
        if command == 'reset': game.reset()
        elif command == 'u': game.undo()
        elif command == 'g' and ranking:
            print('My guess:',ranking[0].student.name)
            if input('Correct? (y/n): ').strip().lower()=='y': return
        elif command == 'r' and ranking: game.reject(ranking[0].student.name)
        elif command in choices and q: game.answer(q.id,choices[command])
