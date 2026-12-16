"""Evaluate TJS expressions in the running game via krhook: python -I tjsq.py "expr" ["expr"...]
Lines starting with @ are function bodies. A global __ser(v) serializer is installed first."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from crawl import run_batch
SER = ('@global.__ser = function(v,d){ if(d===void) d=0; if(d>5) return "..."; '
       'if(typeof v=="Object"){ if(v===null) return "null"; '
       'if(v instanceof "Array"){ var a=[]; for(var i=0;i<v.count;i++) a.add(global.__ser(v[i],d+1)); return "["+a.join(",")+"]"; } '
       'if(v instanceof "Dictionary"){ var k=[]; k.assign(v); var a=[]; for(var i=0;i<k.count;i+=2) a.add(k[i]+":"+global.__ser(k[i+1],d+1)); return "{"+a.join(",")+"}"; } '
       'return "(object)"; } if(typeof v=="String") return "\\""+v+"\\""; return ""+v; }; return "ok";')
sys.stdout.reconfigure(encoding='utf-8')
args = sys.argv[1:]
res = run_batch([SER] + [a if a[0] in '@' else '!' + a for a in args])
for a, r in zip(args, res[1:]):
    print(f'{a}\n  => {r.split(chr(9), 1)[-1]}')
