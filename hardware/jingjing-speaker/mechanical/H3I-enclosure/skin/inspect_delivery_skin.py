"""Independent latest assembly surface snapshot; source skin remains non-solid."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent
code=(ROOT/'inspect_edited_skin.py').read_text(encoding='utf-8').replace("ROOT/'evidence/", "ROOT/'evidence-delivery/")
exec(compile(code,str(ROOT/'inspect_edited_skin.py'),'exec'))
