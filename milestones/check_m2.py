"""Checkpoint M2. Advance pages atomically and mirror late writes."""
from pathlib import Path
import os,subprocess,sys
root=Path(__file__).resolve().parents[1]
out=Path(os.getenv('CHECKPOINT_DIR',str(root/'.local/checkpoints')))/'M2'
sys.exit(subprocess.call([sys.executable,'-IB',str(root/'tests/test_outputs.py'),'--cases','16-23','--output',str(out)]))
