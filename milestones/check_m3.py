"""Checkpoint M3. Detect and correct row drift with rollback on failure."""
from pathlib import Path
import os,subprocess,sys
root=Path(__file__).resolve().parents[1]
out=Path(os.getenv('CHECKPOINT_DIR',str(root/'.local/checkpoints')))/'M3'
sys.exit(subprocess.call([sys.executable,'-IB',str(root/'tests/test_outputs.py'),'--cases','24-29','--output',str(out)]))
