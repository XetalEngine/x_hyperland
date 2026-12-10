"""Build small standalone HTML guides from the same lessons and artwork as the full tour."""
from html import escape
from pathlib import Path

DIRECTORY = Path(__file__).resolve().parent/'first-steps'
LESSON_GUIDES = {
    'file-browser': 'fusion-files', 'archives': 'fusion-files#archives',
    'apps': 'start-menu', 'shortcuts-editor': 'start-menu#properties',
    'waybar': 'start-menu#waybar', 'mix-match': 'start-menu#waybar',
    'media-download': 'media-download', 'wallpaper': 'wallpapers-themes',
    'theme-presets': 'wallpapers-themes#presets', 'control-panel': 'control-panel',
    'monitors': 'displays', 'window-modes': 'window-modes', 'minimize': 'minimize', 'cube': 'cube',
}
GUIDE_IDS = frozenset(path.partition('#')[0] for path in LESSON_GUIDES.values())


def build(data, translate=lambda s: s, code='en_US', rtl=False, *, write=True):
    lessons = {item['id']: item for item in data['lessons']}
    language = code.replace('_', '-')
    extension = '' if code == 'en_US' else '.'+code

    def t(source):
        return escape(translate(source))

    def picture(name, caption):
        return f'<figure><img src="../media/{name}" alt="{t(caption)}"><figcaption>{t(caption)}</figcaption></figure>'

    def steps(lines):
        return '<ol>'+''.join('<li>'+t(line)+'</li>' for line in lines)+'</ol>'

    def section(title, content, anchor=''):
        target = f' id="{anchor}"' if anchor else ''
        return f'<section{target}><h2>'+t(title)+'</h2>'+content+'</section>'

    def shot(image, description, frame=''):
        # The callouts sit over the original pixels. Opening a picture always shows the full capture.
        return (f'<a class="shot {frame}" href="../media/{image}">'
                f'<img src="../media/{image}" alt="{t(description)}"></a>')

    def illustrated_step(instruction, image, description, frame):
        return '<li><h2>'+t(instruction)+'</h2>'+shot(image, description, frame)+'</li>'

    def paragraph(line):
        return '<p>'+t(line)+'</p>'

    def route(*labels):
        return '<p class="path">'+' › '.join(t(label) for label in labels)+'</p>'

    def figure(image, caption, frame=''):
        return '<figure>'+shot(image, caption, frame)+'<figcaption>'+t(caption)+'</figcaption></figure>'

    files = lessons['file-browser']
    archives = lessons['archives']
    file_sections = [
        ('drives', 'This PC', paragraph(files['steps'][0])+paragraph(files['steps'][1])+shot(files['image'], 'This PC')+
         '<details><summary>'+t('Keyboard shortcuts')+'</summary>'+
         paragraph('Double-click a folder to open it. Click the back arrow to return. Press Ctrl + L to type a folder path.')+
         paragraph('Press Ctrl + T for another tab. Press Ctrl + F to search for a file or words inside it.')+'</details>'),
        ('network', 'Network', paragraph(files['steps'][2])+shot('files-network.webp', 'Computers and shared folders')),
        ('preview', 'Preview', paragraph(files['steps'][3])+shot('files-preview.webp', 'Preview')),
        ('properties', 'Drive properties', paragraph(files['steps'][4])+shot('files-drive-properties.webp', 'Drive properties')),
        ('cleaner', 'System Cleaner', paragraph('Click Analyze, review the results, then check the items you want to remove. Click Clean Selected when you are ready.')+
         shot('files-system-cleaner.webp', 'System Cleaner')),
        ('archives', '7-Zip', paragraph(archives['summary'])+paragraph(archives['steps'][0])+shot(archives['image'], '7-Zip')+
         '<div class="archive-settings"><div>'+paragraph(archives['steps'][1])+figure('files-7zip-archive.webp', 'Archive')+
         '</div><div>'+paragraph(archives['steps'][2])+figure('files-7zip-compression.webp', 'CPU threads', 'threads-field')+'</div></div>'+
         paragraph(archives['steps'][3])),
    ]
    places = ('<nav class="places" aria-label="'+t('Fusion Files')+'">'+
              ''.join(f'<a href="#{anchor}">{t(title)}</a>' for anchor, title, _ in file_sections)+'</nav>')
    file_walk = '<div class="files-walk">'+places+'<div>'+''.join(
        section(title, content, anchor) for anchor, title, content in file_sections)+'</div></div>'

    apps = lessons['apps']
    menu_walk = (
        section('Favorites', paragraph(apps['steps'][0])+shot(apps['image'], 'Favorites')+
                paragraph(apps['steps'][3])+shot('start-menu-groups.webp', 'Favorites', 'favorite-group'))+
        section('Individual', figure('waybar-window-mode.png', 'The KDE button beside + is the window mode selector.')+
                route('Right-click a workspace number → Force window layout', 'Individual')+
                paragraph(apps['steps'][1])+paragraph(lessons['shortcuts-editor']['steps'][2])+
                shot('start-menu-properties.webp', 'Always start this shortcut floating (or hold control before clicking the app)'), 'properties')+
        section('Mix & match', route('Fusion Settings', 'Theme', 'Mix & match')+
                paragraph(lessons['waybar']['steps'][0])+
                shot('start-menu-waybar.webp', 'Taskbar variation'), 'waybar')+
        section('Start Menu', route('Fusion Settings', 'Theme', 'Start Menu')+
                paragraph('Mix any Start menu with your desktop theme. Follow desktop theme keeps them matched.')+
                '<p>'+' · '.join(t(label) for label in ('Shortcut labels', 'Icon backgrounds', 'Group strips', 'Left menu'))+'</p>'+
                paragraph('Changes save automatically.')+
                shot('start-menu-style.webp', 'Start menu style')))
    media = lessons['media-download']
    wallpaper = lessons['wallpaper']
    presets = lessons['theme-presets']
    panel = lessons['control-panel']
    panel_walk = (paragraph(panel['steps'][0])+shot(panel['image'], 'Control Panel')+
                  '<div class="iso-tools">'+''.join('<article><h2>'+t(title)+'</h2>'+paragraph(line)+'</article>'
                        for title, line in zip(('System ISO', 'Ventoy USB', 'ISO Burner'), panel['steps'][2:]))+'</div>'+
                  section('Burn ISO…', paragraph('In Fusion Files, right-click an ISO and choose Burn ISO… to open it in the burner. Check the destination, start the write, and wait for verification before removing the drive.')+
                          shot('files-burn-iso.webp', 'Burn ISO…', 'burn-menu')))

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
        'fusion-files': ('Fusion Files', files['where'], files['summary'], file_walk),
        'start-menu': ('Know your Start menu', apps['where'], apps['summary'], menu_walk),
        'media-download': ('YouTube MP3 / MP4', media['where'], media['summary'],
                           steps(media['steps'][:2])+figure(media['image'], 'Selected text captured.', 'media-selection')+
                           section('Download', steps(media['steps'][2:]))),
        'wallpapers-themes': ('Theme & wallpaper', 'Fusion Settings → Theme → Presets', wallpaper['summary'],
                             section('Wallpaper Selector', steps(wallpaper['steps'])+shot(wallpaper['image'], 'Wallpaper Selector'))+
                             section('Presets', route('Fusion Settings', 'Theme', 'Presets')+paragraph(presets['summary'])+
                                     shot(presets['image'], 'Find your next atmosphere'), 'presets')),
        'control-panel': ('Control Panel', panel['where'], panel['summary'], panel_walk),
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
                         t(cube['steps'][-1])+'</p>')),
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
        if write:
            (DIRECTORY/(name+extension+'.html')).write_text(html, encoding='utf-8')
