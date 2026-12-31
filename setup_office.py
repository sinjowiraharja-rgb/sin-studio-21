"""Install the pinned MIT-licensed Agent Office release and add studio links."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OFFICE = ROOT / 'agents_office_app'
RELEASE = '1.20.0'
LINK = '<a id="sinlink" href="http://127.0.0.1:8791/dashboard" target="_blank" rel="noopener" hidden>Buka karya di Sin Studio 21</a>'
JS = "  $('sinlink').hidden = d.source !== 'sin-studio-21';"

def add_links(root):
    index = root / 'site/index.html'
    main = root / 'site/js/main.js'
    html, script = index.read_text(encoding='utf8'), main.read_text(encoding='utf8')
    old_html, old_script = html, script
    html_anchor = '<div id="pdoing"></div>'
    js_anchor = "  $('ptask').textContent = asker === d ? d.text : `${asker.name}: ${asker.text}`;"
    if 'id="sinlink"' not in html:
        if html.count(html_anchor) != 1: raise ValueError('Anchor HTML Agent Office berubah.')
        html = html.replace(html_anchor, html_anchor + LINK)
    if JS not in script:
        if script.count(js_anchor) != 1: raise ValueError('Anchor JavaScript Agent Office berubah.')
        script = script.replace(js_anchor, js_anchor + '\n' + JS)
    if html != old_html: index.write_text(html, encoding='utf8')
    if script != old_script: main.write_text(script, encoding='utf8')

def main():
    if not OFFICE.exists():
        subprocess.run(['git', 'clone', '--depth', '1', '--branch', 'v' + RELEASE,
                        'https://github.com/iskandarputra/agents_office.git', str(OFFICE)], check=True)
    version = json.loads((OFFICE / 'package.json').read_text(encoding='utf8'))['version']
    if version != RELEASE: raise ValueError('Versi Agent Office tidak sesuai: ' + version)
    add_links(OFFICE)
    print('Agent Office siap digunakan.')

if __name__ == '__main__':
    main()
