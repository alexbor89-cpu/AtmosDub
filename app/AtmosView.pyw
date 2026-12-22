# -*- coding: utf-8 -*-
import os, sys, runpy
launcher = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "AtmosDubl.pyw")
sys.argv = [launcher, "--atmosview"] + sys.argv[1:]
runpy.run_path(launcher, run_name="__main__")
