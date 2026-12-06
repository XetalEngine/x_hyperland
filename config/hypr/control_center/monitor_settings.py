"""Edit only the System Monitor action, retaining its hotkey and other bindings."""
from dataclasses import replace
import shlex
import shutil

import keys
import monitor_admin

APPLICATIONS = [('Plasma System Monitor','plasma-systemmonitor'), ('GNOME System Monitor','gnome-system-monitor'),
                ('Mission Center','missioncenter'), ('Xfce Task Manager','xfce4-taskmanager'), ('LXTask','lxtask')]


def choices():
    return [(name,shlex.quote(path)) for name,command in APPLICATIONS if (path:=shutil.which(command))]


def change(store, expected, command=None, administrator=None, reset=False, extract=None, remember=None):
    records,token=store.load()
    if token!=expected: raise keys.ConfigError('Hotkeys changed elsewhere. Reopen the monitor configuration and try again.')
    default=next(b for b in keys.parse(store.defaults.read_text()) if b.id==keys.MONITOR_ID)
    current=next((b for b in records if b.id==keys.MONITOR_ID),None)
    binding=replace(current or default)
    if reset:
        binding.args=default.args; binding.dispatcher=default.dispatcher
    else:
        rules,existing,elevated=keys.application_command(binding.args)
        if command is not None:
            command=command.strip()
            if not command or any(c in command for c in '\n\r\0'): raise keys.ConfigError('Enter an application command on one line.')
            binding.args=rules+command; binding.dispatcher='exec'
        elif binding.dispatcher not in ('exec','execr'):
            raise keys.ConfigError('Choose an application command before enabling sudo.')
        binding.args=keys.administrator_command(binding.args,elevated if administrator is None else administrator)
    updated=[binding if b.id==keys.MONITOR_ID else b for b in records]
    if current is None: updated.append(binding)
    if remember is not None or reset:
        try:monitor_admin.authorize(command or '',bool(remember) and not reset)
        except (OSError,ValueError) as error:raise keys.ConfigError(str(error)) from error
    result=store.apply(updated,expected)
    if extract is not None and command is not None:monitor_admin.save(command,extract)
    if reset:monitor_admin.STATE.unlink(missing_ok=True)
    return result
