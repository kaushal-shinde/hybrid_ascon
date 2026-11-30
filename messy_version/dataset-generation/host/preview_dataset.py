#!/usr/bin/env python3
"""Plot a few saved raw traces; baseline subtraction is for the preview only."""
import argparse,json,os
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/tmp/nexys-dataset-matplotlib')
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    p=argparse.ArgumentParser();p.add_argument('dataset',type=Path);p.add_argument('output',type=Path);p.add_argument('--max-traces',type=int,default=10);args=p.parse_args()
    manifest=json.loads((args.dataset/'manifest.json').read_text());records=[]
    for path in sorted(args.dataset.glob('chunk-*.npz')):
        with np.load(path,allow_pickle=False) as z:
            for i in range(len(z['trace_id'])):
                records.append({k:z[k][i] for k in ('trace_id','traces','sample_interval_s','sample_start_s','initialization_cycles')})
                if len(records)>=args.max_traces:break
        if len(records)>=args.max_traces:break
    if not records:raise SystemExit('No committed traces')
    fig,axes=plt.subplots(2,1,figsize=(10,7),constrained_layout=True)
    for row in records:
        x=(row['sample_start_s']+np.arange(len(row['traces']))*row['sample_interval_s'])*1e6
        y=row['traces'];duration=row['initialization_cycles']/manifest['clock_hz']*1e6
        axes[0].plot(x,y,lw=.6,alpha=.5)
        baseline=y[x>max(duration+1,x.max()*.65)].mean()
        axes[1].plot(x,y-baseline,lw=.65,alpha=.55)
    for ax in axes:
        ax.axvspan(0,duration,color='#edb94b',alpha=.18,label=f'Logical initialization duration ({duration:g} us)')
        ax.grid(alpha=.2);ax.legend(loc='upper right',fontsize=8)
        ax.set_xlabel('Time from scope trigger (us; per-trace origin retained)')
    units='Scope-reported volts' if manifest.get('sample_units')=='scope_reported_volts' else 'Normalized ADC units'
    axes[0].set_ylabel(units);axes[0].set_title('Saved traces, including DC baseline')
    axes[1].set_ylabel(units+', baseline removed');axes[1].set_title('Initialization detail; baseline removal affects this preview only')
    axes[1].set_xlim(-.02,min(duration+1,x.max()))
    fig.suptitle(f"{manifest['algorithm'].upper()} physical pilot: {len(records)} traces, {1/row['sample_interval_s']/1e6:g} MS/s\nNominal {manifest['shunt_ohms']:g} ohm shunt; physical trigger latency not calibrated",fontsize=12)
    args.output.parent.mkdir(parents=True,exist_ok=True);fig.savefig(args.output,dpi=200);plt.close(fig)
    print(args.output)
if __name__=='__main__':main()
