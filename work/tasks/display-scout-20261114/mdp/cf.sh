#!/bin/sh
python -I /c/elish-pc/work/tasks/display-scout-20261114/mdp/cfn.py "$@" | grep -v "^  *\(int\|uint\|longlong\|undefined[0-9]*\|ulonglong\|code\|byte\|ushort\|char\|bool\|float\|short\|undefined\)[0-9a-z_ *]*;$" | grep -v "^$"
