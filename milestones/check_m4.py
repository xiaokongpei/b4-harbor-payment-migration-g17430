"""Checkpoint M4. Prove canary scope, rollback and full-scale replay."""
from pathlib import Path
import os,subprocess,sys
root=Path(__file__).resolve().parents[1]
out=Path(os.getenv('CHECKPOINT_DIR',str(root/'.local/checkpoints')))/'M4'
sys.exit(subprocess.call([sys.executable,'-IB',str(root/'tests/test_outputs.py'),'--cases','30-36','--output',str(out)]))
