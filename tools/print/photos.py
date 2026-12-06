"""Print-resolution copies of every photo on the page: the importer's own crops, from the authors'
original files, without its 1600 px cap. Written to Print_Edition/Links/photos under the page's names."""
import importlib.util, sys, os
from pathlib import Path
R = Path('/Users/andres/Documents/GitHub/MRI_25_Anniversary')
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('imp', R / 'tools' / 'import-stories.py')
imp = importlib.util.module_from_spec(spec); spec.loader.exec_module(imp)
imp.IMAGES = Path(os.path.expanduser('~/Desktop/Chambas/2026_07_MRI_Book/Print_Edition/Links/photos'))
imp.FULL = imp.HALF = 4000      # px: no cap beyond the original's own size
imp.QUALITY = 92
for n in sorted(imp.STORIES):
    imp.build(n, imp.STORIES[n])
