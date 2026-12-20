"""
Корневой conftest.py.
Добавляет каталог проекта в sys.path, чтобы при запуске pytest
импортировался локальный модуль llm.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
