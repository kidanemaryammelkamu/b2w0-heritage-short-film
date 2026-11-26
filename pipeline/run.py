"""One command for the whole film: validate the contract, then run every stage in order.

  python -m pipeline.run                 # whole pipeline (cached items are skipped)
  python -m pipeline.run --from shots    # start at a stage
  python -m pipeline.run --only s04      # force-regenerate one shot through keyframes -> shots -> assemble

Each stage only regenerates items whose inputs changed (see ARCHITECTURE.md).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time

from pipeline.utils import RUN_ID, StoryboardError, load_storyboard

STAGES = ["script", "narration", "keyframes", "shots", "music", "assemble"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", choices=STAGES, default=STAGES[0])
    ap.add_argument("--only", help="shot id to force-regenerate (keyframe, clips, then reassemble)")
    args = ap.parse_args()

    try:
        sb = load_storyboard()
    except StoryboardError as e:
        sys.exit(str(e))
    print(f"storyboard v{sb['version']}: {len(sb['shots'])} shots, valid. run_id {RUN_ID}")

    stages = STAGES[STAGES.index(args.start):]
    if sb["music"].get("use") == "drone" and "music" in stages:
        stages.remove("music")  # director chose the drone; don't spend GPU quota on candidates
        print("music: skipped (music.use = drone)")
    t0 = time.perf_counter()
    for stage in stages:
        cmd = [sys.executable, "-m", f"pipeline.{stage}"]
        if args.only and stage in ("narration", "keyframes", "shots"):
            cmd += ["--only", args.only]
        print(f"\n=== {stage} ===", flush=True)
        if subprocess.run(cmd).returncode != 0:
            sys.exit(f"stage '{stage}' failed; fix it and rerun with --from {stage} (finished items stay cached)")
    print(f"\nfilm done in {time.perf_counter() - t0:.0f}s -> outputs/final/")


if __name__ == "__main__":
    main()
