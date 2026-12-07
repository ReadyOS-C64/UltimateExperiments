#!/usr/bin/env python3
"""Validate the publishable tree, including links, screenshots and disk downloads."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
import hashlib
import json
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'DOCS'
errors = []
C64_LLM_EMBEDS = {
    'https://www.youtube-nocookie.com/embed/qnYL4ZUhqow?start=13',
    'https://www.youtube-nocookie.com/embed/EOZRYfPyuy0',
    'https://www.youtube-nocookie.com/embed/jw8KyRismIQ',
}

class Page(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.file = file
        self.ids = set()
        self.refs = []
        self.title = False
        self.embeds = []
        self.sql_blocks = []
        self.pascal_blocks = []
        self._pascal = None
        self._sql = None
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'code' and 'language-sql' in attrs.get('class', '').split():
            self._sql = []
            if 'hljs' not in attrs.get('class', '').split():
                errors.append('SQL example is missing build-time highlighting')
        if tag == 'code' and 'language-pascal' in attrs.get('class', '').split():
            self._pascal = []
            if 'hljs' not in attrs.get('class', '').split(): errors.append('Pascal example is missing highlighting')
        if tag == 'title': self.title = True
        tiny21_demo = (tag == 'iframe' and self.file == DOCS / 'tiny21/index.html'
                      and attrs.get('src') in C64_LLM_EMBEDS
                      and attrs.get('title'))
        if tiny21_demo:
            self.embeds.append(attrs['src'])
        if tag in ('video', 'audio', 'iframe') and not tiny21_demo:
            errors.append(f'Unexpected media/embed element: {tag}')
        if 'id' in attrs:
            if attrs['id'] in self.ids: errors.append(f'Duplicate anchor: {attrs["id"]}')
            self.ids.add(attrs['id'])
        for key in ('href', 'src', 'poster'):
            if key in attrs: self.refs.append(attrs[key])
    def handle_data(self, data):
        if self._sql is not None: self._sql.append(data)
        if self._pascal is not None: self._pascal.append(data)
    def handle_endtag(self, tag):
        if tag == 'code' and self._sql is not None:
            self.sql_blocks.append(''.join(self._sql))
            self._sql = None
        if tag == 'code' and self._pascal is not None:
            self.pascal_blocks.append(''.join(self._pascal))
            self._pascal = None

pages = {}
for file in DOCS.rglob('*.html'):
    page = Page(file)
    page.feed(file.read_text())
    pages[file] = page
    if not page.title: errors.append(f'{file.relative_to(DOCS)} has no title')
    markdown = file.with_suffix('.md')
    if markdown.exists():
        expected = [block.rstrip('\n') for block in re.findall(r'```sql\n([\s\S]*?)```', markdown.read_text())]
        if expected != page.sql_blocks:
            errors.append(f'{file.relative_to(DOCS)}: highlighted SQL differs from its Markdown source')

if sorted(pages[DOCS / 'tiny21/index.html'].embeds) != sorted(C64_LLM_EMBEDS):
    errors.append('C64 LLM overview must include each approved demo exactly once')

def check_ref(file, url, anchors=False):
    parsed = urlsplit(url)
    if parsed.scheme or parsed.netloc: return
    if parsed.path.startswith('/'):
        errors.append(f'{file.relative_to(DOCS)}: root-relative URL {url}')
        return
    target = (file.parent / unquote(parsed.path)).resolve() if parsed.path else file
    if not target.is_relative_to(DOCS):
        errors.append(f'{file.relative_to(DOCS)}: URL escapes published tree: {url}')
        return
    if not target.exists():
        errors.append(f'{file.relative_to(DOCS)}: missing destination {url}')
        return
    # Check exact case even when the local filesystem is case-insensitive.
    cursor = DOCS
    for part in target.relative_to(DOCS).parts:
        if part not in [p.name for p in cursor.iterdir()]:
            errors.append(f'{file.relative_to(DOCS)}: wrong destination case: {url}')
            break
        cursor = cursor / part
    if anchors and parsed.fragment and target in pages and unquote(parsed.fragment) not in pages[target].ids:
        errors.append(f'{file.relative_to(DOCS)}: missing anchor {url}')

for file, page in pages.items():
    html = file.read_text()
    if file != DOCS / 'readyfs/portable-guide.html' and re.findall(r'data-project="([^"]+)"', html) != ['supereditor', 'readyfs', 'dos64', 'reusql', 'c77', 'runtimepascal', 'tiny21', 'cow64']:
        errors.append(f'{file.relative_to(DOCS)}: experiment navigation order')
    markdown = file.with_suffix('.md')
    if markdown.exists():
        expected_pascal = [b.rstrip('\n') for b in re.findall(r'```pascal\n([\s\S]*?)```', markdown.read_text())]
        if expected_pascal != page.pascal_blocks:
            errors.append(f'{file.relative_to(DOCS)}: Pascal source differs after highlighting')
    for url in page.refs: check_ref(file, url, anchors=True)
for file in DOCS.rglob('*.md'):
    for url in re.findall(r'\]\(([^\s)]+)[^)]*\)', file.read_text()):
        check_ref(file, url)
for file in DOCS.rglob('*'):
    if not file.is_file(): continue
    if file.suffix.lower() in ['.mp4', '.webm', '.mov', '.mp3', '.wav', '.ogg']:
        errors.append(f'Bundled video/audio: {file.relative_to(DOCS)}')
    if file.suffix in ['.md', '.html', '.json', '.txt', '.css', '.js']:
        text = file.read_text()
        if re.search(r'/(?:Users/[^/\s]+|home/(?!web_user)[^/\s]+)', text):
            errors.append(f'Personal home path: {file.relative_to(DOCS)}')
if re.findall(r'^## (.+)$', (DOCS / 'index.md').read_text(), re.M) != ['SuperEditor', 'ReadyFS', 'DOS64 Ultimate', 'ReuSQL64', 'C77 Cyberpunk 77', 'Runtime Pascal', 'C64 LLM', 'COW64']:
    errors.append('Landing-page experiment order')
for original, download in [
    ('ReadyFS/artifacts/readyfs/readyfs-overlay-lab.d81', 'readyfs-overlay-lab.d81'),
    ('ReadyFS/artifacts/readyfs/readyfs-lab.d81', 'readyfs-lab.d81'),
    ('ReuSQL64/build/rsql64_shell.d81', 'rsql64_shell.d81'),
    ('RuntimePascal/releases/runtimepascal.d81', 'runtimepascal.d81'),
    ('RuntimePascal/releases/module-session.d81', 'runtimepascal-module-session.d81'),
]:
    a, b = ROOT / original, DOCS / 'downloads' / download
    if len(a.read_bytes()) != 819200: errors.append(f'Unexpected D81 size: {original}')
    if hashlib.sha256(a.read_bytes()).digest() != hashlib.sha256(b.read_bytes()).digest():
        errors.append(f'Download differs from committed project image: {download}')
for original, download in [
    ('8088DOS64ultimate/downloads/DOS64-development.zip', 'DOS64-development.zip'),
    ('8088DOS64ultimate/examples/EXAMPLES.IMG', 'DOS64-examples.img'),
]:
    if (ROOT / original).read_bytes() != (DOCS / 'downloads' / download).read_bytes():
        errors.append(f'Download differs from source: {download}')
cow64 = ROOT / 'COW64'
cow64_release = cow64 / 'release'
for name in ('cow64-workshop.zip', 'cow64.d64', 'cow64.prg', 'pasture.prg'):
    if (cow64_release / name).read_bytes() != (DOCS / 'downloads' / name).read_bytes():
        errors.append(f'COW64 download differs from the project release: {name}')
if (cow64_release / 'cow64.d64').stat().st_size != 174848:
    errors.append('Unexpected COW64 D64 size')
with zipfile.ZipFile(cow64_release / 'cow64-workshop.zip') as archive:
    members = {
        'README.txt': cow64_release / 'README.txt',
        'Cow64.d64': cow64_release / 'cow64.d64',
        'Cow64.prg': cow64_release / 'cow64.prg',
        'Pasture-Hop.prg': cow64_release / 'pasture.prg',
        'Pasture-Hop.txt': cow64 / 'examples/pasture.moo',
        'Pasture-Hop.png': cow64_release / 'pasture-hop.png',
    }
    if set(archive.namelist()) != set(members) or len(archive.namelist()) != len(members):
        errors.append('COW64 workshop ZIP member list')
    if archive.testzip() is not None:
        errors.append('COW64 workshop ZIP CRC failure')
    for name, original in members.items():
        if name in archive.namelist() and archive.read(name) != original.read_bytes():
            errors.append(f'COW64 workshop ZIP member differs from source: {name}')
super_source = ROOT / 'SuperEditor/releases/SuperEditor-preview.zip'
super_download = DOCS / 'downloads/SuperEditor-preview.zip'
if super_source.read_bytes() != super_download.read_bytes():
    errors.append('SuperEditor Pages download differs from project release')
with zipfile.ZipFile(super_source) as archive:
    expected = {'README.txt', 'SUPEREDITOR.D81', 'BUILD.json', 'SHA256SUMS'}
    if set(archive.namelist()) != expected or len(archive.namelist()) != len(expected):
        errors.append('SuperEditor package member allowlist')
    if archive.testzip() is not None:
        errors.append('SuperEditor package CRC failure')
    build = json.loads(archive.read('BUILD.json'))
    disk = archive.read('SUPEREDITOR.D81')
    if len(disk) != 819200 or build['disk']['bytes'] != len(disk):
        errors.append('SuperEditor package D81 size')
    if build['disk']['sha256'] != hashlib.sha256(disk).hexdigest():
        errors.append('SuperEditor package D81 hash')
    if b'LOAD"SUPEREDITOR",8,1' not in archive.read('README.txt'):
        errors.append('SuperEditor package README lacks startup command')
tiny_zip = ROOT / 'Tiny21/releases/Tiny21-v0.7-C64PROGINFO.zip'
if tiny_zip.read_bytes() != (DOCS / 'downloads' / tiny_zip.name).read_bytes():
    errors.append('C64 LLM Pages download differs from the project release')
with zipfile.ZipFile(tiny_zip) as archive:
    expected = {'PROBE.PRG', 'MODEL.BIN', 'C64PROGINFO.BIN', 'README.md',
                'LICENSE', 'LICENSE-TINY21.txt', 'LICENSE-C64-DUNGEON.txt'}
    if set(archive.namelist()) != expected or len(archive.namelist()) != len(expected):
        errors.append('C64 LLM package member allowlist')
    if archive.testzip() is not None:
        errors.append('C64 LLM package CRC failure')
    program = archive.read('PROBE.PRG')
    if program[:2] != b'\x01\x08' or b'C64 LLM - Little Language Model' not in program:
        errors.append('C64 LLM package must contain the v0.7 console')
    base_hash = hashlib.sha256(archive.read('MODEL.BIN')).hexdigest()
    if base_hash != 'ba89630a6bb1fd2d385e6daeae6bbc27a919996703e12e4beb4ab06136f61a1b':
        errors.append('C64 LLM package Tiny 2.1 model hash')
    if archive.read('C64PROGINFO.BIN') != (ROOT / 'Tiny21/models/C64PROGINFO.BIN').read_bytes():
        errors.append('C64 LLM package C64PROGINFO image differs from the project model')
    tiny_readme = archive.read('README.md').decode()
if any(text not in tiny_readme for text in ('64 MHz', '16 MB', 'USB1', 'TINY64-MODELS', 'F1', 'F3')):
    errors.append('C64 LLM v0.7 archive is missing installation or model-switching instructions')

ultimate_zip = ROOT / 'Tiny21/releases/Tiny21-v0.8-English-Japanese.zip'
if ultimate_zip.read_bytes() != (DOCS / 'downloads' / ultimate_zip.name).read_bytes():
    errors.append('C64 LLM v0.8 Pages download differs from the project ZIP')
with zipfile.ZipFile(ultimate_zip) as archive:
    expected = {'C64LLM.PRG', 'MODEL.BIN', 'C64PROGINFO.BIN', 'E2JROMAJI.BIN',
                'README.md', 'LICENSE', 'LICENSE-TINY21.txt', 'LICENSE-C64-DUNGEON.txt'}
    if set(archive.namelist()) != expected or len(archive.namelist()) != len(expected):
        errors.append('C64 LLM v0.8 package member allowlist')
    if archive.testzip() is not None:
        errors.append('C64 LLM v0.8 package CRC failure')
    for model in ('C64PROGINFO.BIN', 'E2JROMAJI.BIN'):
        if archive.read(model) != (ROOT / 'Tiny21/models' / model).read_bytes():
            errors.append(f'C64 LLM v0.8 ZIP differs from the project model: {model}')
    ultimate_readme = archive.read('README.md').decode()
basic_zip = ROOT / 'Tiny21/releases/Tiny21-v0.8-BASIC.zip'
if basic_zip.read_bytes() != (DOCS / 'downloads' / basic_zip.name).read_bytes():
    errors.append('C64 LLM BASIC Pages download differs from the project ZIP')
with zipfile.ZipFile(basic_zip) as archive:
    expected = {'PROGINFO-BASIC.PRG', 'PROGINFO-BASIC.REU', 'PROGINFO.BAS',
                'README.md', 'LICENSE', 'LICENSE-TINY21.txt', 'LICENSE-C64-DUNGEON.txt'}
    if set(archive.namelist()) != expected or len(archive.namelist()) != len(expected):
        errors.append('C64 LLM BASIC package member allowlist')
    if archive.testzip() is not None:
        errors.append('C64 LLM BASIC package CRC failure')
    model = (ROOT / 'Tiny21/models/C64PROGINFO.BIN').read_bytes()
    reu = archive.read('PROGINFO-BASIC.REU')
    if len(reu) != 4 << 20 or not reu.startswith(model) or reu[0x80000:0x80008] != b'PBAS01\r\n':
        errors.append('C64 LLM BASIC image must contain the C64PROGINFO model and BASIC marker')
    if not archive.read('PROGINFO-BASIC.PRG').startswith(b'\x01\x08'):
        errors.append('C64 LLM BASIC PRG must load at the BASIC program start address')
    for member, source in (('README.md', 'README.md'), ('PROGINFO.BAS', 'proginfo.bas')):
        if archive.read(member) != (ROOT / 'Tiny21/basic' / source).read_bytes():
            errors.append(f'C64 LLM BASIC package differs from source: {member}')
tiny_guide = (DOCS / 'tiny21/DOWNLOAD.html').read_text()
reu_zip = 'https://github.com/ReadyOS-C64/UltimateExperiments/releases/download/v0.8-reu/C64LLM-v0.8-REU.zip'
for name in ('tiny21/index.html', 'tiny21/DOWNLOAD.html'):
    links = pages[DOCS / name].refs
    expected = {f'../downloads/{ultimate_zip.name}', reu_zip, f'../downloads/{basic_zip.name}', 'BASIC.html'}
    if expected.difference(links):
        errors.append(f'{name}: link to all three edition ZIPs and BASIC setup')
for guide in (tiny_readme, ultimate_readme, tiny_guide):
    if any(text not in guide for text in ('64 MHz', '16 MB', 'USB1', 'TINY64-MODELS', 'F1', 'F3')):
        errors.append('C64 LLM setup guide is missing installation or model-switching instructions')
    if any(text in guide for text in ('make_model.py', 'TINY.BIN', 'python3')):
        errors.append('C64 LLM setup guide exposes the developer conversion workflow')
for guide in (ultimate_readme, tiny_guide):
    if any(text not in guide for text in ('C64LLM.PRG', 'E2JROMAJI.BIN', 'F5', 'romaji')):
        errors.append('C64 LLM v0.8 setup guide is missing Japanese model instructions')
if errors:
    raise SystemExit('\n'.join(errors))
print(f'PASS: {len(pages)} HTML pages, Markdown links, anchors, local assets, highlighted SQL preserved, only approved embeds, no bundled media or personal home paths, and matching experiment downloads.')
