"""Print decoded text of dumped files: python -I show.py FILE [maxchars]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from crawl import texts_of
sys.stdout.reconfigure(encoding='utf-8')
n = int(sys.argv[2]) if len(sys.argv) > 2 else 3000
for t in texts_of(Path(sys.argv[1])):
    print(t[:n] if isinstance(t, str) else t)
