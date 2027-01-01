"""Compatibility entry point for the Java workbench and isolated browser suite."""
import os
from pathlib import Path

root = Path(__file__).resolve().parents[1]
script = 'workbench.sh' if os.getenv('DP_PREVIEW') == '1' else 'platform_smoke.sh'
os.chdir(root)
os.execvp('bash', ['bash', 'scripts/' + script])
