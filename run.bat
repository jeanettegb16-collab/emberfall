@echo off
cd /d %~dp0
python -c "import pygame" 2>nul || pip install pygame
python main.py
pause
