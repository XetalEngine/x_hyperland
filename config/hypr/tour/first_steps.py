"""Build small standalone HTML guides from the same lessons and artwork as the full tour."""
from html import escape
from pathlib import Path

DIRECTORY = Path(__file__).resolve().parent/'first-steps'


def build(data, translate=lambda s: s, code='en_US', rtl=False):
    lessons = {item['id']: item for item in data['lessons']}
    language = code.replace('_', '-')
    extension = '' if code == 'en_US' else '.'+code

    def t(source):
        return escape(translate(source))

    def picture(name, caption):
        return f'<figure><img src="../media/{name}" alt="{t(caption)}"><figcaption>{t(caption)}</figcaption></figure>'

    def steps(lines):
        return '<ol>'+''.join('<li>'+t(line)+'</li>' for line in lines)+'</ol>'

    def section(title, content):
        return '<section><h2>'+t(title)+'</h2>'+content+'</section>'

    def shot(image, description, frame=''):
        # The callouts sit over the original pixels. Opening a picture always shows the full capture.
        return (f'<a class="shot {frame}" href="../media/{image}">'
                f'<img src="../media/{image}" alt="{t(description)}"></a>')

    def illustrated_step(instruction, image, description, frame):
        return '<li><h2>'+t(instruction)+'</h2>'+shot(image, description, frame)+'</li>'

    choose_rate = 'Choose your monitor. Refresh rate lists the speeds it supports at the selected resolution.'
    keep_rate = 'Click Apply & preview. Choose Keep changes if the picture looks right, or wait for the previous settings to return.'
    display_steps = ('<ol class="walkthrough">'+
                     illustrated_step('Click Start (Apps) on Waybar.', 'welcome-start.webp', 'Apps', 'start-button')+
                     illustrated_step('Click Fusion Settings in the Start menu.', 'welcome-start.webp', 'Fusion Settings', 'start-menu')+
                     illustrated_step('Click Displays in the sidebar.', 'displays.webp', 'Displays', 'displays-sidebar')+
                     illustrated_step(choose_rate, 'displays.webp', 'Refresh rate', 'rate-control')+
                     illustrated_step(keep_rate, 'keep-display-changes.webp', 'Keep changes', 'keep-changes')+'</ol>')
    mode = lessons['window-modes']
    minimize = lessons['minimize']
    cube = lessons['cube']
    selector = ('<figure class="selector"><div class="selector-diagram" dir="ltr">'+
                shot('waybar-window-mode.png', mode['where'], 'mode-source')+
                '<span class="zoom-arrow" aria-hidden="true"></span>'+
                shot('waybar-mode-detail.png', 'Window mode', 'mode-detail')+
                '</div><figcaption>'+t('The KDE button beside + is the window mode selector.')+'</figcaption></figure>')
    title_bars = '<div class="title-bars">'+''.join(
        '<figure>'+shot(image, 'Add a title bar above the app')+
        '<figcaption>'+t('Title bar')+' · '+t(state)+'</figcaption></figure>'
        for state, image in (('Off', 'welcome-title-bar-off.webp'), ('On', 'welcome-title-bar.webp')))+'</div>'
    modes = (('KDE', 'Windows overlap, with a title bar and buttons above each app.'),
             ('Individual', 'Each app keeps its own tiled or floating behavior.'),
             ('Force tiling', 'Windows fit beside each other in one shared layout.'),
             ('Force floating', 'Windows overlap. Hold Super and drag to place them.'))
    mode_cards = ''.join('<article><h3>'+t(name)+'</h3><p>'+t(line)+'</p></article>'
                         for name, line in modes)
    dock_cards = ''.join('<article>'+picture(image, title)+'<p>'+t(line)+'</p></article>'
                         for title, image, line in zip(
                             ('Animated dock', 'Inside Waybar', 'Classic edge stack'),
                             ('minimize-dock-follow.webp', 'minimize-waybar-none.webp', 'minimize-stack.webp'),
                             minimize['steps'][2:5]))
    pages = {
        'displays': ('Refresh rate', 'Fusion Settings → Displays', 'Choose a refresh rate for a connected display', display_steps),
        'window-modes': ('Window mode', mode['where'], mode['summary'],
                         selector+'<p class="tip">'+t(mode['steps'][4])+'</p><div class="modes">'+mode_cards+'</div>'+
                         section('Title bar', steps((
                             'Hold Super over the window and click the gear. Choose this window or all windows of the app.',
                             'Clear “Add a title bar above the app” for apps with their own controls. In any mode, check it to add a full title bar. Click Apply.',
                          )) + title_bars+'<p>'+t(lessons['welcome']['steps'][0])+'</p>')),
        'minimize': (minimize['title'], 'Fusion Settings → Theme → Window effects → Minimize', minimize['summary'],
                     '<div class="docks">'+dock_cards+'</div><p class="tip">'+
                     t('Inside Waybar works like the Windows or KDE taskbar. Click an app’s button to switch to it or restore it.')+'</p>'+
                     section('Dock location', steps(minimize['steps'][:2]))),
        'cube': (cube['title'], 'Desktop Cube + 3D', cube['summary'],
                 '<div class="cube-turn">'+section(cube['where'], steps(cube['steps'][:3]))+
                 '<figure>'+shot('cube.webp', cube['title'])+'</figure></div>'+
                 section('Workspaces', '<p>'+t('Click + on this monitor’s Waybar to add a workspace. Each new workspace adds a face to its cube.')+'</p>'+
                         shot('waybar-mode-detail.png', 'Workspaces', 'workspace-plus'))+
                 section('Enable Desktop Cube', '<p class="path">'+' › '.join(t(label) for label in
                         ('Fusion Settings', 'Theme', 'Window effects', 'Desktop Cube + 3D'))+'</p><p>'+
                         t('If the gesture is off, check Enable Desktop Cube, then click Apply Cube.')+'</p>')),
    }
    for name, (title, where, introduction, body) in pages.items():
        html = f'''<!doctype html>
<html lang="{language}" dir="{'rtl' if rtl else 'ltr'}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t(title)} · Hyper Fusion</title><link rel="icon" href="../mark.svg"><link rel="stylesheet" href="guide.css"></head>
<body><main><nav><a href="../index{extension}.html#home"><img src="../mark.svg" alt=""> Hyper Fusion</a>
<a href="../index{extension}.html#home">{t('Take the full tour')} →</a></nav>
<header><p class="path">{t(where)}</p><h1>{t(title)}</h1><p>{t(introduction)}</p></header>
{body}</main></body></html>
'''
        (DIRECTORY/(name+extension+'.html')).write_text(html, encoding='utf-8')
