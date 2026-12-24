"""Limited numerical expression trees. No dynamic code execution."""
import ast,math,operator
from django.core.exceptions import ValidationError
ops={ast.Add:('+',operator.add),ast.Sub:('-',operator.sub),ast.Mult:('*',operator.mul),ast.Div:('/',operator.truediv),ast.Pow:('**',math.pow)}
def compile_formula(l):
    try:
        root=ast.parse(l.formula,mode='eval').body
        if sum(1 for _ in ast.walk(root))>70 or not l.lower<l.initial<l.upper or not l.x_label or not l.y_label:raise ValueError
        def build(n,x):
            if isinstance(n,ast.Name) and n.id in ('x','pi'):return (n.id,x if n.id=='x' else math.pi)
            if isinstance(n,ast.Constant) and type(n.value) in (int,float):return (float(n.value),float(n.value))
            if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):
                a,b=build(n.operand,x);return (['neg',a],-b)
            if isinstance(n,ast.BinOp) and type(n.op) in ops:
                a,b=build(n.left,x);c,d=build(n.right,x);symbol,fn=ops[type(n.op)]
                return ([symbol,a,c],fn(b,d))
            if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('sin','cos','exp','sqrt','log','abs','atan','asin') and len(n.args)==1 and not n.keywords:
                a,b=build(n.args[0],x);f=n.func.id;return ([f,a],(abs if f=='abs' else getattr(math,f))(b))
            raise ValueError
        for i in range(401):
            tree,y=build(root,l.lower+(l.upper-l.lower)*i/400)
            if not math.isfinite(y):raise ValueError
        return tree
    except (TypeError,ArithmeticError,SyntaxError,ValueError,RecursionError):
        raise ValidationError('Check the formula, units and slider range. Use lower < initial < upper and finite outputs.')
