"""On-demand second investigation with the first report as memory."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"round8"))
from hindsight import ROOT, summarize, select, propose, read, save

if __name__=="__main__":
    stage=sys.argv[1]
    memory=summarize(ROOT)
    if stage=="select":
        select(HERE/"selection.json",memory)
    elif stage=="propose":
        propose(read(HERE/"selection.json"),read(HERE/"observations.json"),HERE/"proposal.json",memory)
    else:
        raise ValueError(stage)
