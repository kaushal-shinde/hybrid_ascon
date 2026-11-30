#!/usr/bin/env python3
"""Report all 15 SP800-22 families without hiding multiple subtest failures."""
import csv
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
RESULTS=ROOT/'security/results'
FAMILIES=[('Frequency (monobit)',lambda s:s=='frequency'),('Block frequency',lambda s:s=='block-frequency'),('Runs',lambda s:s=='runs'),('Longest run of ones',lambda s:s=='longest-run'),('Binary matrix rank',lambda s:s=='matrix-rank'),('DFT (spectral)',lambda s:s=='dft-spectral'),('Non-overlapping template',lambda s:s.startswith('non-overlapping[')),('Overlapping template',lambda s:s=='overlapping'),('Universal',lambda s:s=='universal'),('Linear complexity',lambda s:s=='linear-complexity'),('Serial',lambda s:s.startswith('serial-')),('Approximate entropy',lambda s:s=='approximate-entropy'),('Cumulative sums',lambda s:s.startswith('cusum-')),('Random excursions',lambda s:s.startswith('random-excursions[')),('Random excursions variant',lambda s:s.startswith('random-excursions-variant['))]

def main():
 with (RESULTS/'sts_detail.csv').open(newline='') as f:raw=list(csv.DictReader(f))
 reports=[]
 for stream in ['ctstream','tag','perm_r10','perm_r6','permrate_r6']:
  source=[r for r in raw if r['label']==stream];used=[]
  for title,test in FAMILIES:
   selected=[r for r in source if test(r['subtest'])]
   if not selected:raise RuntimeError('Missing family: '+title)
   used.extend(r['subtest'] for r in selected)
   worst=min(selected,key=lambda r:float(r['proportion']))
   failed=sum(r['verdict']!='PASS' for r in selected)
   reports.append(dict(stream=stream,test=title,subtests=len(selected),failed_subtests=failed,
    min_uniformity_p=min(float(r['uniformity_p']) for r in selected),min_pass_proportion=float(worst['proportion']),
    worst_passed=int(worst['passed']),worst_sequences=int(worst['sequences']),
    worst_proportion_subtest=worst['subtest'],min_eligible_sequences=min(int(r['sequences']) for r in selected),
    max_eligible_sequences=max(int(r['sequences']) for r in selected),
    family_result='PASS' if failed==0 else 'HAS FAILED SUBTESTS',implementation='repository SP800-22 implementation'))
  assert len(used)==len(source)==188 and len(set(used))==188
 with (RESULTS/'sts_test_families.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(reports[0]));w.writeheader();w.writerows(reports)
 ct=[r for r in reports if r['stream']=='ctstream']
 tex=r'''% Generated from security/results/sts_detail.csv by security/sts/report_test_families.py.
\begin{table}[H]
\centering
\caption{All fifteen SP 800-22 test families on SipCon64 ciphertext:
128 sequences of $10^6$ bits, $\alpha=0.01$. $P_T$ is the second-level
uniformity $p$-value. For families with multiple outputs, columns show
minimum $P_T$, lowest passing proportion (as a count), and failed/total
subtests. Random-excursion counts use eligible sequences only.}
\label{tab:sts}
\footnotesize
\setlength{\tabcolsep}{3pt}
\begin{tabular}{lrrr}
\hline
Test & Min. $P_T$ & Min. pass & Failed/total\\
\hline
'''
 for r in ct:
  tex+=f"{r['test']} & {r['min_uniformity_p']:.4f} & {r['worst_passed']}/{r['worst_sequences']} & {r['failed_subtests']}/{r['subtests']} \\\\\n"
 tex+='\\hline\n\\end{tabular}\n\\end{table}\n'
 (ROOT/'paper/nist-test-table.tex').write_text(tex)
 lines=['# SP 800-22: all fifteen test families','','Source: existing per-subtest results, repository implementation. Cells are failed/total subtests.','', '| Test | Ciphertext | Tags | p10 | p6 | Rate p6 |','| --- | ---: | ---: | ---: | ---: | ---: |']
 for title,_ in FAMILIES:
  rr=[r for r in reports if r['test']==title]
  lines.append('| '+title+' | '+' | '.join(f"{r['failed_subtests']}/{r['subtests']}" for r in rr)+' |')
 lines+=['','Uniformity p-values and passing proportions for all five streams are in sts_test_families.csv. A failed subtest is shown explicitly even when the separate local aggregate diagnostic accepts the stream.','']
 (RESULTS/'sts_test_families.md').write_text('\n'.join(lines))
 print('Verified 15 families and 188 subtests per stream; generated 75 summary rows and paper table.')
 for r in ct:print(r['test'],r['min_uniformity_p'],str(r['worst_passed'])+'/'+str(r['worst_sequences']),str(r['failed_subtests'])+'/'+str(r['subtests']))
if __name__=='__main__':main()
