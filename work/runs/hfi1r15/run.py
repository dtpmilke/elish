"""Control the r15 boot capture. All device operations require --live."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'hfi1r14'))
from host import main


if __name__ == '__main__':
    main(version=15)
