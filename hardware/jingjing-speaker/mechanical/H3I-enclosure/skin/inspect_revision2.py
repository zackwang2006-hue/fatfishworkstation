"""Independent I2 snapshot using the unchanged inspection algorithm."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent
code=(ROOT/'inspect_edited_skin.py').read_text(encoding='utf-8').replace("ROOT/'evidence/", "ROOT/'evidence-I2/")
exec(compile(code,str(ROOT/'inspect_edited_skin.py'),'exec'))
