#!/usr/bin/env python3
"""
exquis_from_swi.py

Usage:
  python exquis_from_swi.py SCALE.swi [--mode midi|keyid|kbm] [--base MIDI] [--kbm FILE] [--outname NAME] [--interval 0.3]

Modes:
  midi  : interpret degrees as scale-degree numbers and map to MIDI notes as (base + degree - 1)
  keyid : interpret degree value as the Exquis key ID directly
  kbm   : use a .kbm file to find which MIDI notes correspond to each degree (preferred if you have a KBM)
"""

import re, argparse, time, sys
from logging import DEBUG

import mido

from color_names import hex_to_rgb127, name_to_hex

KEEPALIVE = mido.Message('sysex', data=[0x00, 0x21, 0x7E, 0x7F, 0x00,0x01 ]) # F0 00 21 7E F7
EXIT = mido.Message('sysex', data=[0x00, 0x21, 0x7E, 0x7F, 0x00,0x00 ]) # F0 00 21 7E F7
# minimal color name -> hex mapping (extend if you need more names)

def parse_swi(path):
    entries = []
    inferred_edo = None
    with open(path, 'r', encoding='utf-8') as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            # skip Scale Workshop comment block style
            if line.startswith('(*') or line.startswith('!'):
                continue
            # try to find title with edo e.g. "31edo meantone[19]"
            mtitle = re.search(r'(\d+)\s*edo', line, re.IGNORECASE)
            if mtitle and not inferred_edo:
                inferred_edo = int(mtitle.group(1))

            # main entry pattern: [2/31> "A♯" navy
            m = re.match(r'^\[([\d]+(?:/\d+)?)>\s*"([^"]+)"\s*(\S+)?', line)
            if m:
                deg_raw = m.group(1)
                label = m.group(2)
                color = m.group(3) if m.group(3) else None
                if '/' in deg_raw:
                    numer, denom = deg_raw.split('/')
                    degree = int(numer)
                    period = int(denom)
                else:
                    degree = int(deg_raw)
                    period = None
                entries.append({'degree': degree, 'period': period, 'label': label, 'color': color})
            # else ignore line
    # determine scale size
    scale_size = None
    periods = [e['period'] for e in entries if e['period']]
    if periods:
        scale_size = periods[0]
    elif inferred_edo:
        scale_size = inferred_edo
    else:
        if entries:
            scale_size = max(e['degree'] for e in entries)
    return entries, scale_size

def parse_kbm(path):
    """
    Simple KBM parser:
    expects lines with "midiKey scaleDegree" e.g. "60 0" or similar.
    Ignores comment lines starting with !
    Returns dict midi_note -> degree
    """
    mapping = {}
    with open(path, 'r', encoding='utf-8') as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith('!') or line.startswith('('):
                continue
            parts = line.split()
            if len(parts) >= 2:
                try:
                    midi = int(parts[0])
                    degree = int(parts[1])
                    mapping[midi] = degree
                except ValueError:
                    continue
    return mapping

def build_pattern_from_swi(entries, mode='midi', base=60, kbm_map=None, scale_size=None):
    keys = []
    for e in entries:
        degree = e['degree']
        color_name = e.get('color')
        hexc = name_to_hex(color_name)
        r,g,b = hex_to_rgb127(hexc)

        if mode == 'keyid':
            key_id = degree
            keys.append({'id': key_id, 'r': r, 'g': g, 'b': b})

        elif mode == 'kbm' and kbm_map:
            # find all midi notes in kbm_map where degree matches
            found = [m for m,d in kbm_map.items() if d == degree]
            if found:
                for midi_note in found:
                    keys.append({'id': midi_note, 'r': r, 'g': g, 'b': b})
            else:
                # fallback to midi mapping if no kbm entry
                key_id = base + (degree - 1)
                keys.append({'id': key_id, 'r': r, 'g': g, 'b': b})
        else:  # mode == 'midi' or fallback
            # map degree -> MIDI note: base + (degree - 1)
            key_id = base + (degree - 1)
            keys.append({'id': key_id, 'r': r, 'g': g, 'b': b})

    return {'keys': keys}

def send_pattern(out, pattern):
    for key in pattern.get('keys', []):
        # SysEx: F0 00 21 7E 03 noteId r g b F7
        msg = mido.Message('sysex', data=[0x00, 0x21, 0x7E, 0x7F,0x04,
                                          int(key['id']) & 0x7F,
                                          int(key['r']) & 0x7F,
                                          int(key['g']) & 0x7F,
                                          int(key['b']) & 0x7F,
                                          0x00])
        out.send(msg)
        if DEBUG:
            print(msg)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('swi', help='.swi file from Scale Workshop')
    parser.add_argument('--mode', choices=['midi','keyid','kbm'], default='midi')
    parser.add_argument('--base', type=int, default=60, help='base MIDI note for degree->midi mapping (midi mode)')
    parser.add_argument('--kbm', help='path to .kbm file (required if --mode kbm)')
    parser.add_argument('--outname', help='partial name of MIDI output device (default: choose first with Exquis)')
    parser.add_argument('--interval', type=float, default=0.3, help='keepalive+pattern repeat interval (secs)')
    args = parser.parse_args()

    entries, scale_size = parse_swi(args.swi)
    if not entries:
        print("No entries parsed from", args.swi)
        sys.exit(1)

    kbm_map = None
    if args.mode == 'kbm':
        if not args.kbm:
            print("Mode 'kbm' requires --kbm FILE")
            sys.exit(1)
        kbm_map = parse_kbm(args.kbm)
        if not kbm_map:
            print("Warning: no mappings parsed from kbm; falling back to midi mapping.")

    pattern = build_pattern_from_swi(entries, mode=args.mode, base=args.base, kbm_map=kbm_map, scale_size=scale_size)

    print("Pattern built. Keys:", len(pattern.get('keys', [])))
    print("Available MIDI outputs:")
    for n in mido.get_output_names():
        print("  ", n)

    out_name = None
    if args.outname:
        out_name = next((n for n in mido.get_output_names() if args.outname in n), None)
    else:
        out_name = next((n for n in mido.get_output_names() if 'Exquis' in n), None)
        if not out_name:
            # fallback: take first output
            outs = mido.get_output_names()
            out_name = outs[0] if outs else None

    if not out_name:
        print("No MIDI outputs found. Connect Exquis and retry.")
        sys.exit(1)

    print("Using MIDI out:", out_name)
    out = mido.open_output(out_name)

    try:
        while True:
            out.send(KEEPALIVE)
            send_pattern(out, pattern)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("Exiting...")
        out.send(EXIT)

if __name__ == '__main__':
    main()
