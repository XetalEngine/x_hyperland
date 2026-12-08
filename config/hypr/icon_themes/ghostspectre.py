"""Violet file folders and cut-glass application symbols for Ghost Spectre."""
from xml.sax.saxutils import escape


def svg(name, catalog, symbol):
    label, group, kind, _ = catalog[name]
    gradients = """<defs>
    <linearGradient id="violet" x2=".25" y2="1"><stop stop-color="#c9a4ff"/>
    <stop offset=".45" stop-color="#9666ed"/><stop offset="1" stop-color="#513192"/></linearGradient>
    <linearGradient id="paper" x2=".4" y2="1"><stop stop-color="#faf2ff"/><stop offset="1" stop-color="#cbb1ed"/></linearGradient>
    </defs>"""
    if kind == 'folder' or (group == 'Places' and name.startswith('folder-')):
        body = '<path d="M5 48V14Q5 9 10 9H23L29 15H53Q58 15 58 21V49Z" fill="#7650bb" stroke="#e4caff" stroke-width="1.4"/>'
        body += '<path d="M8 20H54Q60 20 60 25V49Q60 54 54 54H10Q5 54 5 49V25Q5 20 8 20Z" fill="url(#violet)" stroke="#ae8be3" stroke-width="1.3"/><path d="M10 23H54" stroke="#e5ceff" stroke-opacity=".75"/>'
        if kind == 'folder':
            body += '<path d="M46 38a7 7 0 0 1-8-7 8 8 0 1 0 8 7Z" fill="#efddff"/>'
        else:
            body += '<g transform="translate(8 11) scale(.76)" fill="none" stroke="#fff1ff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">'+symbol(kind)+'</g>'
    elif kind.startswith('file-'):
        body = '<path d="M14 5H37L51 19V56Q51 59 48 59H16Q13 59 13 55Z" fill="url(#paper)" stroke="#77519f" stroke-width="1.5"/><path d="M37 6V19H50" fill="#a581d2"/>'
        body += '<g transform="translate(8 12) scale(.73)" fill="none" stroke="#54347e" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">'+symbol(kind)+'</g>'
    else:
        body = '<g transform="translate(-8 -8) scale(1.25)" fill="none" stroke="#30184e" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">'+symbol(kind)+'</g>'
        body += '<g transform="translate(-8 -8) scale(1.25)" fill="none" stroke="url(#violet)" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round">'+symbol(kind)+'</g>'
        body += '<path d="M46 52h7" fill="none" stroke="#88e5f0" stroke-width="2" stroke-linecap="round"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><title>{escape(label)} · Ghost Spectre</title>{gradients}{body}</svg>\n'
