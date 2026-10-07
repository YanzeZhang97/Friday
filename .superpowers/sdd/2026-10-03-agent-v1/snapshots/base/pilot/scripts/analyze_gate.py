"""Print and save the development-gate tables. Usage: pilot/run.sh python scripts/analyze_gate.py [--out DIR]"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cap_pilot.gate_report import gate_tables, write_markdown

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "..", "outputs", "pilot", "dev_gate"))
    a = ap.parse_args(); out = os.path.abspath(a.out)
    t = gate_tables(out)
    with open(os.path.join(out, "gate_tables.json"), "w") as f: json.dump(t, f, indent=1)
    write_markdown(t, os.path.join(out, "gate_report.md"))
    print(open(os.path.join(out, "gate_report.md")).read())

if __name__ == "__main__": main()
