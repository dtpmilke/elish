"""Run the ordinary HANG6 suite; no production functions are mocked here."""
from pathlib import Path
import unittest
if __name__=='__main__':
    with (Path(__file__).parent/'test-regression-results.txt').open('w') as stream:
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.discover(str(Path(__file__).parent),'test_*.py'))
    raise SystemExit(not result.wasSuccessful())
