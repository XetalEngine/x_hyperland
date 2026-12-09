"""Generate the offline reading editions from the original guides and catalog."""
import ast
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys

from fusion_language import LANGUAGES, DEFAULT, catalog

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tour.first_steps import build as build_first_steps
FIELDS = {'title', 'summary', 'where', 'steps', 'tryit', 'note', 'description',
          'category', 'caption', 'tags', 'keywords'}


class LocalHTML(HTMLParser):
    def __init__(self, translate, language):
        super().__init__(convert_charrefs=False)
        self.translate = translate
        self.language = language
        self.output = []
        self.verbatim = set()

    def handle_starttag(self, tag, attrs):
        original = self.get_starttag_text()
        for name, value in attrs:
            if value is None:
                continue
            replacement = value
            if name in ('aria-label', 'title', 'placeholder', 'alt', 'data-copied', 'data-select', 'data-success', 'data-failure') or (tag == 'meta' and dict(attrs).get('name') == 'description' and name == 'content'):
                replacement = self.translate(value)
            elif tag == 'html' and name == 'lang':
                replacement = self.language.replace('_', '-')
            elif tag == 'html' and name == 'data-language-name':
                replacement = LANGUAGES[self.language]['name']
            elif tag == 'script' and value == 'data.js' and name == 'src':
                replacement = 'data.' + self.language + '.js'
            if replacement != value:
                original = re.sub(r'(\s'+re.escape(name)+r'=)(["\']).*?\2',
                                  lambda m: m[1]+'"'+html.escape(replacement, quote=True)+'"', original, count=1)
        if LANGUAGES[self.language].get('direction') == 'rtl' and tag in ('html', 'pre', 'code', 'kbd', 'samp'):
            direction = 'rtl' if tag == 'html' else 'ltr'
            original = original[:-1] + ' dir="' + direction + '">'
        self.output.append(original)
        if tag in ('code', 'pre', 'kbd', 'script', 'style', 'samp'): self.verbatim.add(tag)

    def handle_endtag(self, tag):
        self.output.append('</'+tag+'>')
        self.verbatim.discard(tag)

    def handle_data(self, text):
        source = text.strip()
        if not self.verbatim and source:
            value = self.translate(source)
            if source != value:
                text = text.replace(source, html.escape(value, quote=False), 1)
        self.output.append(text)

    def handle_entityref(self, name): self.output.append('&'+name+';')
    def handle_charref(self, name): self.output.append('&#'+name+';')
    def handle_decl(self, decl): self.output.append('<!'+decl+'>')
    def handle_comment(self, text): self.output.append('<!--'+text+'-->')


def guide_data(value, translate, field=None):
    if isinstance(value, list):
        return [guide_data(item, translate, field) for item in value]
    if isinstance(value, dict):
        return {key: guide_data(item, translate, key) for key, item in value.items()}
    return translate(value) if isinstance(value, str) and field in FIELDS else value


def build(code, *, collect=None):
    strings = catalog(code)
    def translate(source):
        if collect is not None: collect.add(source)
        return strings.get(source, source)
    tour = ROOT / 'tour'
    def output(path, content):
        if collect is None: path.write_text(content, encoding='utf-8')
    for folder in (tour, ROOT / 'network_help'):
        parser = LocalHTML(translate, code)
        parser.feed((folder / 'index.html').read_text())
        parser.close()
        output(folder / ('index.'+code+'.html'), ''.join(parser.output))
    for source in sorted((tour/'media').glob('*.vtt')):
        if len(source.suffixes) != 1: continue
        cues = [translate(line) if line and line != 'WEBVTT' and '-->' not in line and not line.isdigit() else line
                for line in source.read_text().splitlines()]
        output(source.with_suffix('.'+code+'.vtt'), '\n'.join(cues).rstrip('\n')+'\n')
    raw = (tour/'data.js').read_text().removeprefix('window.FUSION_TOUR = ').rstrip(';\n')
    source_data = json.loads(raw)
    build_first_steps(source_data, translate, code, LANGUAGES[code].get('direction') == 'rtl', write=collect is None)
    data = guide_data(source_data, translate)
    # Static labels used by the shared reader script. Identifiers, routes and
    # lesson levels stay stable for search, filtering and saved progress.
    script = (tour/'app.js').read_text()
    literals = re.findall(r"""\bt\(\s*("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')""", script)
    messages = {key: translate(key) for key in map(ast.literal_eval, literals)}
    for key in ('All levels','Beginner','Intermediate','Advanced','Everything','With video','With a video'):
        messages[key] = translate(key)
    dump = lambda obj: json.dumps(obj, ensure_ascii=False, separators=(',',':'))
    output(tour/('data.'+code+'.js'), 'window.FUSION_TOUR = '+dump(data)+';\nwindow.FUSION_TOUR_TEXT = '+dump(messages)+';\n')


if __name__ == '__main__':
    for code in LANGUAGES:
        if code != DEFAULT: build(code)
