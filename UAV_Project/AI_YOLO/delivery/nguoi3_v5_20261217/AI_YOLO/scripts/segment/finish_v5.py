"""Finalize candidates using validation, then score frozen tests, calibrate and export."""
import argparse,json,subprocess,sys,time
from pathlib import Path
from datasets import ROOT
from evaluate_v5 import validate_candidates,fixed_tests
from average_v5 import average
BASE=ROOT/"reports/improvement_v5"
def invoke(name,log):
    with (BASE/log).open("w",encoding="utf8") as fp:
        subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).with_name(name))],stdout=fp,stderr=subprocess.STDOUT,check=True)
def main():
    p=argparse.ArgumentParser();p.add_argument("--run",type=Path,required=True);p.add_argument("--compare-run",type=Path,action="append",required=True);p.add_argument("--wait",action="store_true")
    a=p.parse_args();run=a.run.resolve();previous=[p.resolve() for p in a.compare_run]
    if a.wait:
        for _ in range(180):
            marker=BASE/"latest_run.json"
            try:
                ready=marker.exists() and Path(json.loads(marker.read_text())["run"]).resolve()==run
            except json.JSONDecodeError:ready=False
            if ready:break
            time.sleep(10)
        else:raise TimeoutError("Training completion marker not available")
    chosen=validate_candidates(run,compare_runs=previous)
    if not chosen["meets_validation_target"]:
        print("Trying compatible checkpoint weight averages, validation only",flush=True)
        average(previous[-1]/"weights/best_focus.pt",run/"weights/best_focus.pt",run)
        chosen=validate_candidates(run,compare_runs=previous)
    (BASE/"final_validation_selection.json").write_text(json.dumps(chosen,indent=2),encoding="utf8")
    test=fixed_tests(chosen)
    print("TARGET STATUS",test["target_status"],flush=True)
    print("NATIVE STATUS",test["native_target_status"],flush=True)
    invoke("calibrate_v5.py","calibration.log")
    invoke("export_v5.py","export_final.log")
    print((BASE/"final_output.json").read_text(),flush=True)
if __name__=="__main__":main()
