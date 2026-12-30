"""Checkpoint M1. Preserve the old API and freeze a restartable upper bound."""
from pathlib import Path
import os,subprocess,sys
root=Path(__file__).resolve().parents[1]
out=Path(os.getenv('CHECKPOINT_DIR',str(root/'.local/checkpoints')))/'M1'
sys.exit(subprocess.call([sys.executable,'-IB',str(root/'tests/test_outputs.py'),'--cases','1-15','--output',str(out)]))
