#!/usr/bin/env python3
"""One armed capture + one independently verified FPGA operation per dataset row."""
import argparse
import datetime
import importlib.metadata
import json
import math
from pathlib import Path
import secrets
import sys
import time
import numpy as np
from common import ALGORITHMS,PROJECT,ROOT,Reference,inputs
from store import Store,sha256
from initialization import INITIALIZATION,POST_INIT_HOLD_CYCLES
from transport import Target


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--algorithm',required=True,choices=ALGORITHMS)
    p.add_argument('--backend',choices=['tek-mso24','cw-lite'],default='cw-lite')
    connection=p.add_mutually_exclusive_group()
    connection.add_argument('--visa-resource',default='auto',help='MSO24 USB/TCPIP VISA resource; auto selects one Tektronix USB device')
    connection.add_argument('--scope-ip',help='MSO24 IPv4 address for VXI-11 over Ethernet')
    p.add_argument('--scope-socket-port',type=int,help='With --scope-ip, use the configured SCPI socket port instead of VXI-11')
    p.add_argument('--sample-rate',type=float,default=625e6,help='MSO24 requested sample rate in samples/s')
    p.add_argument('--volts-per-div',type=float,default=.02,help='MSO24 CH1 scale, volts/div')
    p.add_argument('--offset-volts',type=float,default=0,help='MSO24 CH1 vertical offset')
    p.add_argument('--trigger-level',type=float,default=1.65,help='MSO24 CH2 rising-edge trigger level in probe-tip volts')
    p.add_argument('--scope-timeout',type=float,default=10)
    p.add_argument('--port',help='Nexys J6 USB-UART, e.g. /dev/serial/by-id/...')
    p.add_argument('--mode',choices=['enc','dec','both'],default='enc')
    p.add_argument('--traces',type=int,default=200000,help='accepted traces PER mode')
    p.add_argument('--message-bytes',type=int,default=4);p.add_argument('--ad-bytes',type=int,default=4)
    p.add_argument('--samples',type=int,default=6000);p.add_argument('--decimate',type=int,default=1)
    p.add_argument('--gain-db',type=float,default=0);p.add_argument('--adc-phase',type=int,default=0)
    p.add_argument('--key-policy',choices=['random','fixed','split'],default='split')
    p.add_argument('--seed',help='64 hex digits; omit to persist a fresh seed in the run directory')
    p.add_argument('--chunk-size',type=int,default=100)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--window',choices=['full','prefix'],default=None,help='Defaults to prefix for MSO24 and full for CW-Lite')
    p.add_argument('--measurement',choices=['jp3-shunt','cw505-em'],default='jp3-shunt')
    p.add_argument('--shunt-ohms',type=float,default=.1)
    p.add_argument('--probe-gain',type=float,default=10,help='Recorded CW501 nominal gain; not an ADC calibration')
    p.add_argument('--notes',default='',help='Probe settings/position, supply, board revision, ambient conditions')
    p.add_argument('--bitstream',type=Path,help='Defaults to build/fpga/ALGORITHM/dataset.bit')
    p.add_argument('--synthetic',action='store_true',help='Pipeline test only: no FPGA, no CW, synthetic traces')
    return p


def scope_setup(args):
    if args.backend=='tek-mso24':
        from tek_mso24 import TekMSO24,lan_resource
        resource=lan_resource(args.scope_ip,args.scope_socket_port) if args.scope_ip else args.visa_resource
        scope=TekMSO24(resource,samples=args.samples,sample_rate=args.sample_rate,
            volts_per_div=args.volts_per_div,offset=args.offset_volts,
            trigger_level=args.trigger_level,timeout=args.scope_timeout)
        return scope,scope.actual
    import chipwhisperer as cw
    scope=cw.scope()
    try:
        scope.default_setup()
        # Never enable CW target power or drive FPGA pins with CW clock/serial.
        scope.io.target_pwr=False;scope.io.hs2=None
        scope.io.tio1='high_z';scope.io.tio2='high_z';scope.io.tio3='high_z';scope.io.tio4='high_z'
        scope.io.glitch_hp=False;scope.io.glitch_lp=False
        scope.trigger.triggers='tio4';scope.adc.basic_mode='rising_edge'
        scope.adc.samples=args.samples;scope.adc.offset=0;scope.adc.decimate=args.decimate;scope.adc.timeout=5
        scope.gain.db=args.gain_db
        scope.clock.adc_src='extclk_x4';scope.clock.adc_phase=args.adc_phase
        for _ in range(20):
            scope.clock.reset_adc();time.sleep(.1)
            if scope.clock.adc_locked:break
        if not scope.clock.adc_locked:raise RuntimeError('ADC clock not locked: check JA2 -> HS1')
        time.sleep(.6)  # Frequency counter needs time to settle after lock.
        hz=float(scope.clock.adc_freq)
        if not math.isclose(hz,40000000,rel_tol=.03):raise RuntimeError(f'Unexpected ADC clock {hz}; expected 40 MHz')
        actual={'samples':int(scope.adc.samples),'decimate':int(scope.adc.decimate),
                'gain_db':float(scope.gain.db),'adc_hz':hz,'requested_adc_phase':args.adc_phase,
                'scope_serial':str(scope.sn),'settings':str(scope)}
        if actual['samples']!=args.samples or actual['decimate']!=args.decimate:raise RuntimeError('Scope did not accept requested sample settings')
        return scope,actual
    except BaseException:
        scope.dis();raise


def main(argv=None):
    args=parser().parse_args(argv)
    if args.scope_socket_port is not None:
        if not args.scope_ip:raise SystemExit('--scope-socket-port requires --scope-ip')
        if not 1<=args.scope_socket_port<=65535:raise SystemExit('Scope socket port must be in 1..65535')
    if args.window is None:args.window='prefix' if args.backend=='tek-mso24' else 'full'
    nominal_rate=args.sample_rate if args.backend=='tek-mso24' else 40000000
    if not(0<=args.message_bytes<=256 and 0<=args.ad_bytes<=64):raise SystemExit('Supported message 0..256 B; AD 0..64 B')
    limit=10000000 if args.backend=='tek-mso24' else 24400
    if args.traces<=0 or args.chunk_size<=0 or not 1<=args.samples<=limit or not 1<=args.decimate<=65535:
        raise SystemExit('Invalid count/chunk/sample/decimation limits')
    effective_rate=nominal_rate/args.decimate
    if args.backend=='tek-mso24' and args.decimate!=1:raise SystemExit('MSO24 uses --sample-rate; --decimate must remain 1')
    if not all(math.isfinite(v) and v>0 for v in (nominal_rate,args.volts_per_div,args.scope_timeout)):raise SystemExit('Rate, scope timeout and volts/div must be finite and positive')
    if not all(math.isfinite(v) for v in (args.offset_volts,args.trigger_level)):raise SystemExit('Invalid scope voltage setting')
    if args.samples/effective_rate>POST_INIT_HOLD_CYCLES/10000000:raise SystemExit('ADC window exceeds FPGA post-initialization hold; reduce record duration')
    if not args.synthetic and not args.port:raise SystemExit('--port is required for real acquisition')
    if args.shunt_ohms<=0 or args.probe_gain<=0:raise SystemExit('Shunt resistance and probe gain must be positive')
    name=args.algorithm
    if name=='elephant' and args.message_bytes>64:raise SystemExit('Elephant core buffers at most 64 message bytes')
    reference=Reference(name)
    args.out.mkdir(parents=True,exist_ok=True)
    seedfile=args.out/'seed.hex'
    if seedfile.exists():
        seed=bytes.fromhex(seedfile.read_text().strip())
        if args.seed and seed.hex()!=args.seed.lower():raise SystemExit('Seed differs from existing run')
    else:
        seed=bytes.fromhex(args.seed) if args.seed else secrets.token_bytes(32)
        if len(seed)!=32:raise SystemExit('Seed must contain 32 bytes')
        try:
            with seedfile.open('x') as f:f.write(seed.hex()+'\n')
        except FileExistsError:raise SystemExit('Run directory concurrently initialized; rerun')
    if len(seed)!=32:raise SystemExit('Invalid persisted seed')
    scope=None;target=None
    try:
        if args.synthetic:
            actual={'samples':args.samples,'decimate':args.decimate,'gain_db':args.gain_db,'adc_hz':nominal_rate,'synthetic':True,'backend':args.backend}
            bit_hash=None;source_manifest=None
        else:
            bit=args.bitstream or PROJECT/'build/fpga'/name/'dataset.bit'
            source_path=bit.parent/'built-sources.json'
            if sha256(bit)!=(bit.parent/'bitstream.sha256').read_text().strip():raise RuntimeError('Bitstream digest does not match completed build')
            bit_hash=sha256(bit)
            source_manifest=json.loads(source_path.read_text())
            if source_manifest['algorithm']!=name or source_manifest.get('capture_phase')!='initialization':raise RuntimeError('Bitstream manifest algorithm mismatch')
            for path,digest in source_manifest['sources'].items():
                if sha256(ROOT/path)!=digest:raise RuntimeError(f'FPGA source changed since manifest: {path}; rebuild')
            target=Target(args.port,name)
            scope,actual=scope_setup(args)
        modes=['enc','dec'] if args.mode=='both' else [args.mode]
        versions={}
        for package in ('numpy','pyserial','chipwhisperer','pyvisa','pyvisa-py','pyusb'):
            try:versions[package]=importlib.metadata.version(package)
            except importlib.metadata.PackageNotFoundError:versions[package]=None
        for mode in modes:
            manifest={'schema':'nexys-a7-initialization-v2','algorithm':name,'mode':mode,
                'synthetic':args.synthetic,'requested_traces':args.traces,
                'random_key_traces':args.traces//2 if args.key_policy=='split' else (args.traces if args.key_policy=='random' else 0),
                'fixed_key_traces':args.traces-args.traces//2 if args.key_policy=='split' else (args.traces if args.key_policy=='fixed' else 0),'message_bytes':args.message_bytes,
                'ad_bytes':args.ad_bytes,'key_policy':args.key_policy,'seed':seed.hex(),
                'clock_hz':10000000,'backend':args.backend,'requested_scope':{'samples':args.samples,'decimate':args.decimate,
                'gain_db':args.gain_db if args.backend=='cw-lite' else None,'adc_phase':args.adc_phase if args.backend=='cw-lite' else None,
                'sample_rate':nominal_rate,'volts_per_div':args.volts_per_div if args.backend=='tek-mso24' else None,
                'offset_volts':args.offset_volts if args.backend=='tek-mso24' else None,
                'trigger_level':args.trigger_level if args.backend=='tek-mso24' else None},
                'capture_phase':'initialization','initialization_definition':INITIALIZATION[name][2],
                'post_init_hold_cycles':POST_INIT_HOLD_CYCLES,'window':args.window,'measurement':args.measurement,'shunt_ohms':args.shunt_ohms,
                'probe_gain':args.probe_gain,'notes':args.notes,'bitstream_sha256':bit_hash,
                'fpga_sources':source_manifest,'reference_manifest':json.loads((PROJECT/'build/references'/f'{name}.json').read_text()),
                'reference_binary_sha256':sha256(PROJECT/'build/references'/f'{name}.so'),
                'collector_sha256':{p.name:sha256(p) for p in sorted((PROJECT/'host').glob('*.py'))},
                'sample_units':'scope_reported_volts' if args.backend=='tek-mso24' else 'normalized_adc_relative','library_versions':versions}
            store=Store(args.out/name/mode,manifest);pending=[]
            try:
                if store.next_id>args.traces:raise RuntimeError('Dataset has too many rows')
                session={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':actual,'port':args.port,
                         'resume_trace_id':store.next_id,'chunk_size':args.chunk_size}
                with open(store.path/'sessions.jsonl','a') as f:f.write(json.dumps(session)+'\n')
                print(f'{name} {mode}: resume {store.next_id}/{args.traces}',flush=True)
                for index in range(store.next_id,args.traces):
                    record=inputs(seed,name,index,args.traces,args.key_policy,args.message_bytes,args.ad_bytes)
                    ct_tag=reference.call('enc',record['key'],record['nonce'],record['ad'],record['plaintext'])
                    ciphertext,tag=ct_tag[:-ALGORITHMS[name].tag],ct_tag[-ALGORITHMS[name].tag:]
                    if reference.call('dec',record['key'],record['nonce'],record['ad'],ct_tag)!=record['plaintext']:
                        raise RuntimeError('Reference round-trip mismatch')
                    if args.synthetic:
                        rng=np.random.default_rng(index)
                        trace=rng.normal(0,.01,args.samples).astype(np.float32);cycles=100;init_cycles=20
                        hw_data=ciphertext if mode=='enc' else record['plaintext'];hw_tag=tag
                    else:
                        target.load(mode,record,ciphertext,tag)
                        scope.arm();target.run(index)
                        if scope.capture():raise TimeoutError('Scope capture timed out; trace is NOT accepted')
                        trace=np.asarray(scope.get_last_trace(),dtype=np.float32)
                        raw=np.asarray(scope.get_last_trace(as_int=True))
                        if len(trace)!=args.samples or not np.isfinite(trace).all():raise RuntimeError('Invalid captured trace')
                        lo,hi=(-128,127) if args.backend=='tek-mso24' else (0,1023)
                        if np.any(raw<=lo) or np.any(raw>=hi):raise RuntimeError('ADC clipping; adjust CH1 scale/CW gain and null probe before restarting')
                        if args.backend=='cw-lite' and not scope.clock.adc_locked:raise RuntimeError('ADC clock lost lock during capture')
                        hw_data,hw_tag,cycles,init_cycles=target.result(mode,args.message_bytes,index)
                    expected=ciphertext if mode=='enc' else record['plaintext']
                    if hw_data!=expected or (mode=='enc' and hw_tag!=tag):raise RuntimeError('FPGA output differs from independent C oracle')
                    if args.backend=='tek-mso24' and not args.synthetic:
                        pre=scope.preamble
                        start_s=pre['xzero']-pre['pt_off']*pre['xincr']
                        end_s=start_s+len(trace)*pre['xincr']
                        if end_s>POST_INIT_HOLD_CYCLES/10000000:raise RuntimeError('Waveform extends beyond protected capture hold')
                    else:
                        start_s=0;end_s=len(trace)/effective_rate
                    if args.window=='full' and (init_cycles+16)/10000000>end_s:
                        raise RuntimeError('Record does not cover initialization plus margin; increase samples or use --window prefix')
                    pending.append({'trace_id':index,'traces':trace,'key':record['key'],'nonce':record['nonce'],
                        'plaintext':record['plaintext'],'associated_data':record['ad'],'ciphertext':ciphertext,'tag':tag,
                        'sample_interval_s':scope.preamble['xincr'] if args.backend=='tek-mso24' and not args.synthetic else 1/effective_rate,'sample_start_s':start_s,
                        'vertical_multiplier':scope.preamble['ymult'] if args.backend=='tek-mso24' and not args.synthetic else 1.0,
                        'vertical_offset_codes':scope.preamble['yoff'] if args.backend=='tek-mso24' and not args.synthetic else 0.0,
                        'vertical_zero_volts':scope.preamble['yzero'] if args.backend=='tek-mso24' and not args.synthetic else 0.0,
                        'key_class':record['key_class'],'cycles':cycles,'initialization_cycles':init_cycles,'timestamp_ns':time.time_ns(),
                        'verified':1,'auth_ok':1})
                    if len(pending)>=args.chunk_size:
                        store.append(pending);pending=[];print(f'{name} {mode}: {store.next_id}/{args.traces}',flush=True)
                store.append(pending);pending=[]
                print(f'{name} {mode}: COMPLETE ({store.next_id} accepted)',flush=True)
            except BaseException as exc:
                # Validated rows preceding the failing operation remain paired and resumable.
                store.append(pending);store.log_failure(store.next_id,exc);raise
            finally:store.close()
    finally:
        if scope is not None:scope.dis()
        if target is not None:target.close()

if __name__=='__main__':main()
