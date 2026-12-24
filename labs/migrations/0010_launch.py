"""Add 68 labs without replacing a site owner's existing material."""
import ast,json,math,operator
from django.db import migrations
from django.conf import settings


LEVELS=['Undergraduate','Advanced undergraduate','Graduate']
FIELDS=[(11,'Mechanics'),(14,'Oscillations'),(18,'Waves & sound'),(23,'Fluid mechanics'),(31,'Thermodynamics'),
        (35,'Electromagnetism'),(37,'Electronics'),(42,'Electromagnetism'),(44,'Electronics'),(50,'Optics'),
        (53,'Quantum mechanics'),(55,'Relativity'),(56,'Nuclear physics'),(58,'Quantum mechanics'),
        (62,'Statistical mechanics'),(63,'General relativity'),(64,'Cosmology'),(66,'Condensed matter'),(67,'Computational physics')]

def compute(node,x):
    if isinstance(node,ast.Constant):return node.value
    if isinstance(node,ast.Name):return {'x':x,'pi':math.pi}[node.id]
    if isinstance(node,ast.UnaryOp):return -compute(node.operand,x)
    if isinstance(node,ast.BinOp):
        op={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Pow:math.pow}[type(node.op)]
        return op(compute(node.left,x),compute(node.right,x))
    return dict(abs=abs,sqrt=math.sqrt,exp=math.exp,sin=math.sin,cos=math.cos,atan=math.atan,asin=math.asin,log=math.log)[node.func.id](compute(node.args[0],x))

def seed(apps,editor):
    Lesson=apps.get_model('labs','Lesson')
    lines=(settings.BASE/'launch.txt').read_text().splitlines()
    urls=json.loads((settings.BASE/'launch_sources.json').read_text())
    quotes=json.loads((settings.BASE/'launch_quotes.json').read_text())
    assert len(lines)==len(urls)==len(quotes)==68
    for i,(row,src,quote) in enumerate(zip(lines,urls,quotes)):
        key,title,x,y,bounds,formula,equation,question,explain,challenge,prompt,correct,a,b=row.split('|')
        low,high,initial=map(float,bounds.split())
        tree=ast.parse(formula,mode='eval').body
        def out(v):return compute(tree,v)
        def show(v):return f'{v:.6g}'
        unit=y.split(' (',1)[0]
        left=round(low+0.2*(high-low),5)
        right=round(low+0.6*(high-low),5)
        trial=round(low+0.85*(high-low),5)
        delta=out(right)-out(left)
        if abs(delta)<1e-8:
            right=initial
            delta=out(right)-out(left)
        field=next(f for end,f in FIELDS if i<=end)
        level=2 if i in (59,60,61,62,63,66,67) else 1 if i in (10,11,13,14,23,28,30,31,39,42,43,44,50) or i>=51 else 0
        intro,_,rest=explain.partition('. ')
        if not rest or intro[-1].isdigit() and rest[:1].isdigit():intro,rest=explain,explain
        else:intro+='.'
        slug=key
        while Lesson.objects.filter(pk=slug).exists():slug='new-'+slug
        Lesson.objects.create(slug=slug,position=32+i,title=title,field=field,level=LEVELS[level],formula=formula,
            x_label=x,y_label=y,lower=low,upper=high,initial=initial,question=question,introduction=intro,
            observation=f'Record {y} at three settings of {x}. Look for changes in slope or direction.',
            test_prompt=f'Before moving the slider, predict the result at {x} = {show(right)}. Compare it with your measured result.',
            law=equation+". Use the units shown on the axes.",challenge=challenge,prompt=prompt,correct=correct,alternative_one=a,alternative_two=b,
            worked_example=f'Set {x} to {show(initial)}. With x in the displayed units, {formula.replace("**","^").replace("pi","π")} gives {show(out(initial))} for {y}.',
            reading=f'Compare the assumptions in this model with the treatment in {src[0]}. Which experimental conditions would you check first?',
            source_name=src[0],source_url=src[1],citation=src[0],textbook_url=src[1],excerpt=quote,
            equation=equation,derivation=rest,problem=f'Calculate {y} for {x} = {show(trial)}. Use the constants in this lab.',
            solution=out(trial),reasoning=f'In the displayed units, substitute x = {show(trial)} in {formula.replace("**","^").replace("pi","π")}. The result is {show(out(trial))}.',
            transfer=f'How much does {y} change when {x} goes from {show(left)} to {show(right)}? Give the signed difference.',
            transfer_answer=delta)

class Migration(migrations.Migration):
    dependencies=[('labs','0009_seed_readings')]
    operations=[migrations.RunPython(seed)]
