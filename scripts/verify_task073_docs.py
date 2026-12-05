from pathlib import Path
from urllib.parse import unquote
import re
import xml.etree.ElementTree as ET
from docx import Document

root = Path('.').resolve()
files = [Path('.specify/memory/stack.md'), Path('.ai-log/TASK-073.md')]
files += list(Path('specs/001-align-clinic-docs').rglob('*.md'))
files += list(Path('docs/current').rglob('*.md'))
broken = []
checked = 0
for file in files:
    content = file.read_text(encoding='utf-8-sig')
    for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)', content):
        if '://' in target or target.startswith('#'):
            continue
        path = (file.parent / unquote(target.split('#')[0])).resolve()
        checked += 1
        if not path.exists():
            broken.append((str(file), target))
assert not broken, f'Broken links: {broken}'
print(f'Markdown links: {checked} local targets exist')

for path in Path('docs/current/diagrams').glob('*'):
    if path.suffix in ('.bpmn', '.drawio'):
        ET.parse(path)
        print(f'XML: {path.name} parses')
    elif path.suffix == '.dbml':
        source = path.read_text(encoding='utf-8-sig')
        assert source.count('{') == source.count('}'), path
        assert 'user_id bigint [not null, unique]' in source, path
        appointment = re.search(r'Table appointment\s*\{([^}]*)\}', source, re.S)
        assert appointment and re.search(r'policy_id\s+bigint\s+\[not null', appointment.group(1)), path
        print(f'DBML: {path.name} braces, patient account and required booking policy pass')

doc = Document('docs/current/ТЗ.docx')
body = '\n'.join(p.text for p in doc.paragraphs)
body += '\n' + '\n'.join(c.text for t in doc.tables for r in t.rows for c in r.cells)
for phrase in ('администратор пациентов не создаёт', 'без реального второго фактора', 'реальные SMS не отправляются', 'архивный визит не импортируются', 'услугу выбранного врача'):
    assert phrase.lower() in body.lower(), phrase
assert len(doc.tables) == 20
print(f'DOCX: opens, {len(doc.paragraphs)} paragraphs, {len(doc.tables)} tables, core rules present')

cards = list(Path('Lab-3/Задачи').glob('TASK-*.md'))
assert len(cards) >= 73
print(f'Original task cards present: {len(cards)}')
