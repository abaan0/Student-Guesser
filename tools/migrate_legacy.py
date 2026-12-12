"""Read the original Python decision tree with AST (never execute it).
Extract conservative, neutral traits to a local CSV database.
"""
import argparse
import ast
import csv
import json
from pathlib import Path
import subprocess
import sys
from collections import defaultdict

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from student_guesser.data import load_dataset, audit

# Explicit allowlist from the original program. Equivalent question wordings
# share an ID. Distinct concepts (playing football vs knowledge) remain distinct.
GROUPS = {
 'glasses': ('Does your person wear spectacles?', ['Does he wear spectacles?', 'Does she wear spectacles?']),
 'shirts': ('Does your person usually wear shirts?', ['Does he usually wear shirts?', 'Does he wear shirts frequently?']),
 'investing': ('Does your person invest in the stock market?', ['Does he invest in the stock market?']),
 'cat': ('Does your person have a pet cat?', ['Does he have a cat?', 'Does she have a pet cat?']),
 'driving': ('Is your person good at driving?', ['Good at driving cars?']),
 'gaming': ('Is your person good at video games?', ['Is he good at video games?']),
 'football': ('Is your person good at football?', ['Is he good at football?']),
 'maths': ('Is your person good at mathematics?', ['Is he really good at mathematics?']),
 'editing': ('Is your person interested in video editing?', ['Is he into Video editing?']),
 'gym': ('Does your person go to the gym?', ['Does he go to gym?', 'Does she go to the gym?']),
 'pc_games': ('Is your person interested in PC games?', ['Is he into PC games?']),
 'ball_knowledge': ('Does your person have good football knowledge?', ['Good Ball Knowledge?', 'Does he have good ball knowledge?', 'Good ball knowledge?']),
 'assignments': ('Has your person helped classmates with assignments?', ['Does he help everyone with assignments?', 'Has helped everyone with assignments?']),
 'academics': ('Is your person good in academics?', ['Is he good in academics?', 'Good in academics?', 'Is she good in academics?']),
 'drama': ('Was your person in the college drama team?', ['Is he in the college Drama team?']),
 'camera': ('Is your person interested in cameras?', ['Interest in camera?']),
 'chess': ('Is your person good at chess?', ['Good at chess?']),
 'basketball': ('Is your person good at basketball?', ['Is he good at basketball?']),
 'clubs': ('Was your person involved in college clubs?', ['Is he involved in any college clubs?', 'Is she in any college clubs?']),
 'cricket': ('Is your person good at cricket?', ['Good in Cricket?']),
 'singing': ('Is your person good at singing?', ['Good in singing?', 'is she known for singing?']),
 'choir': ('Was your person in the college choir?', ['Is she in the college choir team?']),
 'notes': ('Has your person helped classmates with notes?', ['Helps Everyone With Her Notes?']),
}
# Unlisted questions (e.g. sensitive attributes, private locations, insults and
# inside jokes) are traversed to discover names but never become traits.
QUESTION_MAP={v.casefold(): k for k,(_,variants) in GROUPS.items() for v in variants}

def question_text(node):
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='ask_question' and len(node.args)==1 and isinstance(node.args[0],ast.Constant) and isinstance(node.args[0].value,str):
        return node.args[0].value
    return None

def extract(source):
    tree=ast.parse(source)
    main=next((n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main'),None)
    if not main: raise ValueError('Original main() function not found')
    roots=[n for n in main.body if isinstance(n,ast.If) and question_text(n.test) is not None]
    if len(roots)!=1: raise ValueError('Expected exactly one top-level question tree in original main()')
    found=defaultdict(list); omitted=set(); used=set()
    def walk(statements, facts, current=None):
        states=[(facts,current)]
        for stmt in statements:
            new=[]
            for f,name in states:
                if isinstance(stmt,ast.If):
                    raw=question_text(stmt.test)
                    if raw is None: raise ValueError('Unsupported condition inside legacy tree')
                    key=QUESTION_MAP.get(raw.casefold())
                    if key: used.add(key)
                    else: omitted.add(raw)
                    for value,branch in [(True,stmt.body),(False,stmt.orelse)]:
                        copy={k:set(v) for k,v in f.items()}
                        if key: copy.setdefault(key,set()).add(value)
                        new.extend(walk(branch,copy,name))
                elif isinstance(stmt,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='character' for t in stmt.targets):
                    if not isinstance(stmt.value,ast.Constant) or not isinstance(stmt.value.value,str): raise ValueError('Unsupported character assignment')
                    new.append((f,stmt.value.value.strip()))
                elif isinstance(stmt,ast.Pass): new.append((f,name))
                else: raise ValueError('Unsupported statement inside legacy decision tree: '+type(stmt).__name__)
            states=new
        return states
    for facts,name in walk(roots,{}):
        if name: found[name].append(facts)
    if not found: raise ValueError('No characters extracted')
    ids=[k for k in GROUPS if k in used]
    if not ids: raise ValueError('No supported neutral questions found')
    result={}; review=[]
    for name,paths in sorted(found.items(),key=lambda x:x[0].casefold()):
        row={}
        for key in ids:
            values=[p.get(key,set()) for p in paths]
            observed=set().union(*values)
            # Only retain values asserted on every possible path for this person.
            if len(observed)==1 and all(v==observed for v in values):
                row[key]='Yes' if True in observed else 'No'
            else:
                row[key]=''
                if observed:
                    review.append([name,key,'contradictory' if len(observed)>1 else 'missing on some paths'])
        result[name]=row
    return ids,result,review,{'named_paths':sum(map(len,found.values())), 'excluded_question_wordings':len(omitted)}

def write_csv(path,headers,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f); w.writerow(headers); w.writerows(rows)

def migrate(source, out):
    ids,people,review,counts=extract(source)
    out=Path(out)
    if out.exists(): raise FileExistsError(f'{out} already exists; refusing to overwrite local data. Use another --out directory.')
    out.mkdir(parents=True)
    write_csv(out/'questions.csv',['id','question'],[[k,GROUPS[k][0]] for k in ids])
    write_csv(out/'students.csv',['name',*ids],[[name,*[traits[k] for k in ids]] for name,traits in people.items()])
    write_csv(out/'review.csv',['name','trait','reason'],review)
    stats=audit(load_dataset(out))
    stats.update(counts); stats['review_items']=len(review)
    (out/'migration-report.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf-8')
    return stats

def main():
    p=argparse.ArgumentParser(description='Migrate original Student Guesser to a private CSV database')
    g=p.add_mutually_exclusive_group(required=True); g.add_argument('--source',type=Path); g.add_argument('--git-ref')
    p.add_argument('--out',type=Path,default=ROOT/'private')
    a=p.parse_args()
    try:
        source=a.source.read_text(encoding='utf-8-sig') if a.source else subprocess.run(['git','show',a.git_ref+':main.py'],cwd=ROOT,check=True,capture_output=True,text=True,encoding='utf-8').stdout
        result=migrate(source,a.out)
    except (ValueError,OSError,subprocess.CalledProcessError,SyntaxError) as exc: p.exit(2,f'Migration failed: {exc}\n')
    print(f"Imported {result['students']} students and {result['questions']} neutral questions from {result['named_paths']} named paths.")
    print(f"Known traits: {result['known']}/{result['total']}; ambiguous observations: {result['review_items']}")
    print('Review private/students.csv and migration-report.json. No missing traits were invented.')

if __name__=='__main__': main()
