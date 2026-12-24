#!/bin/sh
# EMBERFALL static checks: compile every module, then the art-library suite.
set -e
python -B -m compileall -q -f .
python -B -m unittest tests.test_art_library -v
