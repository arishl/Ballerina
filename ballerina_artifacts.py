"""Read function evidence from thin Mach-O and ELF artifacts with LLVM objdump."""

import re
import shutil
import subprocess
import sys
from pathlib import Path


def objdump(*args):
    tool = shutil.which('llvm-objdump') or ('/usr/bin/objdump' if sys.platform == 'darwin' else None)
    if not tool:
        raise ValueError('Install LLVM and put llvm-objdump on PATH.')
    p = subprocess.run([tool, *args], capture_output=True, text=True, errors='replace', timeout=30)
    if p.returncode:
        raise ValueError(p.stderr.strip() or 'llvm-objdump failed')
    return p.stdout


def byte_order(path):
    with path.open('rb') as stream:
        header = stream.read(6)
    if header.startswith(b'\x7fELF') and header[5:6] in (b'\x01', b'\x02'):
        return 'little' if header[5] == 1 else 'big'
    for order in ('little', 'big'):
        if int.from_bytes(header[:4], order) in (0xfeedface, 0xfeedfacf):
            return order
    raise ValueError('Select a thin Mach-O or ELF object file or executable.')


def instructions(path, symbol, stop, order, first=False):
    address = int(symbol['address'], 16)
    args = ['-dlC', '-j', symbol['section'].split(',')[-1], f'--start-address={address}']
    if first:
        stop = address + 1
    if stop is not None:
        args.append(f'--stop-address={stop}')
    text = objdump(*args, str(path))
    rows = []
    location = None
    for line in text.splitlines():
        loc = re.match(r'^;\s+(.+?):(\d+)(?: \(discriminator \d+\))?$', line)
        if loc:
            location = {'file': loc[1], 'line': int(loc[2])} if int(loc[2]) else None
        ins = re.match(r'^\s*([0-9a-f]+):\s+([0-9a-f]+(?: [0-9a-f]+)*?)(?: {2,}| *\t)\s*(\S.*)$', line)
        if ins:
            raw = b''.join(int(word, 16).to_bytes(len(word) // 2, order) for word in ins[2].split())
            rows.append({'address': '0x' + ins[1], 'bytes': raw.hex(' '), 'instruction': ins[3], 'source': location})
    return rows


def inspect_artifact(path, query, selection=None):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or not query.strip():
        raise ValueError('Select an artifact file and enter a function name.')
    order = byte_order(path)
    symbols = []
    for line in objdump('-t', '-C', str(path)).splitlines():
        match = re.match(r'^([0-9a-f]+)\s+.*?\bF\s+(\S+)\s+(.*)$', line)
        if not match:
            continue
        addr, section, name = match.groups()
        size = 0
        if not section.startswith('__'):
            field, name = name.split(None, 1)
            size = int(field, 16)
        symbols.append(({'name': name, 'address': hex(int(addr, 16)), 'section': section,
                         'id': f'{section}:{addr}'}, int(addr, 16), size))
    matches = [s for s in symbols if query in s[0]['name'] and (selection is None or selection == s[0]['id'])]
    exact = [s for s in matches if query == s[0]['name']]
    matches = exact or matches
    report = {'artifact': str(path), 'query': query, 'count': len(matches)}
    if not matches:
        return dict(report, message='No matching function body in the symbol table. The function may be inlined or stripped.')
    if len(matches) > 20:
        return dict(report, message='More than 20 matches. Use a more specific name.')
    choices = []
    for symbol, address, size in matches:
        end = address + size if size else min((a for s, a, _ in symbols if s['section'] == symbol['section'] and a > address), default=None)
        rows = instructions(path, symbol, end, order, first=len(matches) > 1)
        choices.append(dict(symbol, source=rows[0]['source'] if rows else None))
        if len(matches) == 1:
            if not rows:
                raise ValueError('LLVM returned no instructions for the selected function.')
            return dict(report, symbol=choices[0], instructions=rows,
                        source_locations='available' if any(r['source'] for r in rows) else 'unavailable')
    return dict(report, matches=choices, message='Select a signature or pass its id as selection.')
