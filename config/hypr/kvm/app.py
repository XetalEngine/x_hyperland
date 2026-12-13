#!/usr/bin/env python3
"""The full vmstart_2 editor integrated into the isolated Hyprland desktop."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language.fusion_language import tr as tr_ui
import argparse
import json
import os
import subprocess
import fcntl
import shlex
import time

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'backend'))
sys.path.insert(0,str(ROOT/'backend/lib'))
import portable

from PyQt6.QtCore import Qt,QTimer,QSize,QEvent
from PyQt6.QtGui import QCursor,QGuiApplication
from PyQt6.QtNetwork import QLocalServer,QLocalSocket
from PyQt6.QtWidgets import QApplication,QLabel,QPushButton,QMessageBox,QWidget,QHBoxLayout,QSizePolicy,QCheckBox
import vmstart2
from vmstart2 import VMStart2
import virtual_gpu
import theme as backend_theme
sys.path.insert(0,str(ROOT.parent/'theme'))
import runtime as desktop_theme
import wheel_guard
from icons import icon
from window_chrome import window_controls,toggle_maximized
from interface_settings import InterfaceSettingsDialog, read_preferences
from package_ui import PackagesPanel
from account_ui import AccountHeader
from activity import supervisor_active
sys.path.append(str(ROOT.parent))
from session_ui.ipc import send


class KVMSettings(VMStart2):
    def _apply_theme(self,*_):
        self._update_modified()

    def _set_profile_title(self):
        self.setWindowTitle(tr_ui('KVM Settings · ')+vmstart2.profiles.NAMES[self.profile_id])

    def _size_and_centre(self):
        screen=QGuiApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        rect=screen.availableGeometry()
        self.resize(QSize(1780, 967).boundedTo(rect.size() - QSize(24, 48)))

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Window|Qt.WindowType.FramelessWindowHint)
        self.interface_path = ROOT / 'state/interface.json'
        self.interface_preferences = read_preferences(self.interface_path, ('Wizard',))
        self.setMinimumSize(800,560)
        self.theme_bar.hide()
        brand=self.findChild(QLabel,'appLogo');brand.setPixmap(vmstart2.QPixmap());brand.setText(tr_ui('KVM Settings'))
        brand.setAccessibleName(tr_ui('KVM Settings'));brand.setToolTip(tr_ui('Windows and Apple virtual machines'))
        brand.setStyleSheet('font-size:21px; font-weight:700;');brand.setFixedWidth(brand.sizeHint().width())
        bar=self.centralWidget().layout().itemAt(0).layout()
        self.chip=QLabel();self.chip.setPixmap(icon('chip',desktop_theme.colors()['Accent'],30).pixmap(30,30));bar.insertWidget(0,self.chip)
        self.window_controls=window_controls(self);bar.addWidget(self.window_controls)
        self._decorate_pages()
        self.account_header=AccountHeader(self)
        self.account_actions=QWidget(self)
        actions=QHBoxLayout(self.account_actions);actions.setContentsMargins(0,0,0,0)
        actions.setSpacing(bar.spacing());actions.addWidget(self.account_header)
        # Keep account controls beside Save, moving the whole group below the
        # title bar when a smaller display cannot fit both groups in one row.
        index=bar.indexOf(self.btn_save)
        while index<bar.indexOf(self.window_controls):
            item=bar.takeAt(index)
            if item.widget():actions.addWidget(item.widget())
            else:actions.addItem(item)
        bar.insertWidget(bar.indexOf(self.window_controls),self.account_actions)
        self.account_actions.setSizePolicy(QSizePolicy.Policy.Maximum,QSizePolicy.Policy.Fixed)
        self.app_settings_button = QPushButton(tr_ui('Settings'))
        self.app_settings_button.setObjectName('appSettingsButton')
        self.app_settings_button.setToolTip(tr_ui('Window buttons, shown pages and About KVM Settings'))
        self.app_settings_button.clicked.connect(self.open_interface_settings)
        bar.insertWidget(bar.indexOf(self.window_controls), self.app_settings_button)
        self.account_row=QHBoxLayout();self.account_row.setContentsMargins(0,0,0,0);self.account_row.addStretch()
        self.centralWidget().layout().insertLayout(1,self.account_row)
        self._account_wrapped=False
        self.account_header.login_requested.connect(self.package_panel.sign_in)
        self.account_header.logout_requested.connect(self.package_panel.disconnect_account)
        self.package_panel.account_changed.connect(self._refresh_account_header)
        self.package_panel.message.connect(self.status.setText)
        self._refresh_account_header()
        self.setWindowIcon(icon('chip',desktop_theme.colors()['Accent']))
        QApplication.instance().hypr_theme.changed.connect(self._theme_changed)
        if not self.cfg.data.get('wizard',{}).get('complete'):
            self._select_tab_by_name('Wizard')
        import health
        health.install(self)
        self.apply_interface_preferences()
        self.saved_setup = self.setup_revision()

    def open_interface_settings(self):
        from navigation import PAGES
        entries = [(key, self.navigation.items[key].text(), self.navigation.items[key].icon(), tr_ui(description))
                   for key, group, title, description, keywords in PAGES if key not in self.navigation.blocked_pages]
        InterfaceSettingsDialog('KVM Settings', self.interface_path, entries,
                                self.apply_interface_preferences, self, ('Wizard',),
                                about_description=tr_ui('Windows and Apple virtual machines, integrated into Hyper Fusion.'),
                                about_credits='Built on vmstart_2.').exec()

    def apply_interface_preferences(self, values=None):
        if values is not None: self.interface_preferences = values
        self.window_controls.setVisible(self.interface_preferences['show_window_controls'])
        # Wizard remains hidden initially, but can now be added to navigation.
        self.navigation.hidden_pages.clear()
        self.navigation.set_user_hidden_pages(self.interface_preferences['hidden_pages'])
        self._layout_account_actions()

    def _refresh_all(self):
        if hasattr(self,'cfg'):
            import editions
            editions.apply(self.cfg.data)
        super()._refresh_all()
        if hasattr(self,'issue_delegate'):
            import health
            health.refresh(self)

    def _page_changed(self,index):
        super()._page_changed(index)
        if hasattr(self,'issue_delegate'):
            import health
            health.refresh(self)

    def _theme_changed(self):
        self.setWindowIcon(icon('chip',desktop_theme.colors()['Accent']))
        self.chip.setPixmap(icon('chip',desktop_theme.colors()['Accent'],30).pixmap(30,30))
        self._fill_features()
        self._fill_smbios()
        self._layout_account_actions()
        self.update()

    def _refresh_account_header(self):
        self.account_header.refresh(self.package_panel.account,busy=bool(self.package_panel.job))

    def _layout_account_actions(self):
        if not hasattr(self,'_account_wrapped'):return
        root=self.centralWidget().layout();bar=root.itemAt(0).layout()
        margins=root.contentsMargins()
        required=bar.minimumSize().width()+margins.left()+margins.right()
        if self._account_wrapped:required+=self.account_actions.minimumSizeHint().width()+bar.spacing()
        wrapped=self.width()<required
        if wrapped==self._account_wrapped:return
        if wrapped:
            bar.removeWidget(self.account_actions);self.account_row.addWidget(self.account_actions)
        else:
            self.account_row.removeWidget(self.account_actions)
            bar.insertWidget(bar.indexOf(self.window_controls),self.account_actions)
        self._account_wrapped=wrapped

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self._layout_account_actions()

    def _toggle_maximized(self):
        toggle_maximized(self)

    def show_for_session(self):
        self.showNormal()

    def setup_revision(self):
        profile = vmstart2.profiles.selected(portable.data_root())
        paths = self._paths(profile)
        path = paths.session if paths.session.is_file() else paths.template
        try:
            state = path.stat()
            return path, state.st_ino, state.st_mtime_ns, state.st_size
        except OSError:
            return path, None

    def set_editor_polling(self, active):
        # The resident editor only needs these UI updates while it is open.
        for timer in (self._dirty_timer, self._hist_timer, self.issue_timer,
                      self.tab_virtual.timer, self.tab_dual.timer, self.tab_split.timer):
            if active: timer.start()
            else: timer.stop()
        if not active: self.issue_delegate.timer.stop()

    def mouseDoubleClickEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and event.position().y()<62:
            self._toggle_maximized();event.accept();return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self,event):
        if event.button()==Qt.MouseButton.LeftButton and event.position().y()<62 and self.windowHandle():
            self.windowHandle().startSystemMove();event.accept();return
        super().mousePressEvent(event)

    def _decorate_pages(self):
        panel=PackagesPanel(self._busy,self.tab_paths,switch_edition=self._switch_edition)
        panel.changed.connect(self._refresh_all)
        panel.inventory_changed.connect(self._health_changed)
        self.tab_paths.components_host.layout().insertWidget(0,panel,1)
        self.tab_paths.components_hint.hide()
        self.package_panel=panel
        if not getattr(self,'_wizard_connected',False):
            self.tab_wizard.finished.connect(self._wizard_finished)
            self.tab_wizard.component_page.connect(self._mount_components)
            self.tabs.currentChanged.connect(lambda _:self._mount_components(self.tab_wizard.component_host))
            self._wizard_connected=True
        self.tab_wizard.components_ready=self._components_ready
        self._mount_components(self.tab_wizard.component_host)
        self.tab_virtual.before_launch=lambda:self._ready(self.tab_virtual._launch,mode='virtual')
        self.tab_dual.before_launch=lambda:self._ready(self.tab_dual._launch)
        self.tab_split.before_launch=lambda:self._ready(self.tab_split._launch,mode='split')
        import launch_permission,launch_wait
        self.tab_virtual.run_operation=lambda work:launch_wait.run(work,self)
        self.tab_split.run_operation=lambda work:launch_wait.run(work,self)
        self.remember_launch=QCheckBox(tr_ui('Do not ask for sudo again for this VM setup'))
        self.remember_launch.setChecked(launch_permission.preferred())
        self.remember_launch.setEnabled(self.cfg.profile=='windows')
        self.remember_launch.setToolTip(tr_ui('Approve this Windows Virtual GPU setup once. Other sudo commands still require authentication. '
            'Changes to the setup, kernel or launch code need approval again. Physical passthrough and other launch modes use normal authentication.'))
        self.remember_launch.toggled.connect(self._remember_launch_changed)
        self.forget_launch=QPushButton(tr_ui('Forget VM launch permission'))
        self.forget_launch.clicked.connect(lambda:self._remember_launch_changed(False))
        permission_layout=self.tab_virtual.log.parentWidget().layout()
        permission_layout.addWidget(self.remember_launch)
        permission_row=QHBoxLayout();permission_row.addStretch();permission_row.addWidget(self.forget_launch)
        permission_layout.addLayout(permission_row)
        from module_warning import ModuleWarning
        self.module_warnings=[ModuleWarning(button,self._install_compatible_kernel) for button in
                              (self.btn_launch,self.tab_virtual.btn_launch,self.tab_dual.btn_launch,self.tab_split.btn_launch)]
        self._refresh_module_status()
        self.tab_hw.capture_gpu_rom=self._capture_gpu_rom
        self.tab_wizard.capture_gpu_rom=self._capture_gpu_rom
        self.tab_dual.capture_gpu_rom=self._capture_gpu_rom
        self.tab_machine.create_bridge.connect(self._create_bridge)
        self.tab_wizard.create_bridge.connect(self._create_bridge)
        self.tab_paths.enable_local_ssh.connect(self._enable_local_ssh)
        panel.active.connect(lambda busy: self.tab_paths.guest_ssh_enable.setEnabled(not busy)
                             if hasattr(self.tab_paths, 'guest_ssh_enable') else None)
        if hasattr(self.tab_tpm,'btn_repair'):
            self.tab_tpm.btn_repair.clicked.connect(self._repair_tpm)
            self.tab_tpm.checks_changed.connect(self._health_changed)
            self.tab_tpm.action_requested.connect(self._tpm_action)
            panel.message.connect(self.tab_tpm.action_status.setText)
        panel.active.connect(lambda busy:self.tab_tpm.set_actions_busy(busy)
                             if hasattr(self.tab_tpm,'btn_repair') else None)

    def _switch_edition(self,edition):
        import editions,checkpoint,copy
        checkpoint.save(self)
        previous=copy.deepcopy(self.cfg.data);old=editions.selected()
        try:
            editions.switch(self.cfg.data,edition)
            portable.prepare_firmware();portable.prepare_tpm_workspace()
            self._refresh_all();checkpoint.save(self)
        except Exception:
            self.cfg.data.clear();self.cfg.data.update(previous)
            editions.select(old)
            self._refresh_all();checkpoint.save(self)
            raise
        self.status.setText(editions.EDITIONS[edition][0]+tr_ui(' selected. Your guest files and settings are retained.'))

    def _health_changed(self):
        if hasattr(self,'issue_delegate') and not getattr(self,'_checking_health',False):
            import health
            health.refresh(self)

    def _refresh_module_status(self):
        if not getattr(self,'package_panel',None):return
        import module_policy,platform,packages
        text,detail=module_policy.warning(self.cfg.data,self.package_panel.release)
        entry=packages.component_entries(self.package_panel.release).get('kvm-amd',{})
        kernel=entry.get('kernel','') if module_policy.requested(self.cfg.data) and packages.cpu_vendor()=='amd' else ''
        if kernel==platform.release():kernel=''
        for label in getattr(self,'module_warnings',[]):
            label.setText(text);label.setToolTip(detail);label.setVisible(bool(text))
            label.kernel_action(kernel,available=not bool(self.package_panel.job))
        # Inventory callbacks can run while the panel is releasing a job.
        # Prepare a matching download on the next event-loop turn, before the
        # user needs to launch a guest. Loading modules remains a launch action.
        if not hasattr(self,'_module_prepare_timer'):
            self._module_prepare_timer=QTimer(self)
            self._module_prepare_timer.setSingleShot(True)
            self._module_prepare_timer.timeout.connect(
                lambda:self._prepare_optional_module() if self.isVisible() else None)
        if not self._module_prepare_timer.isActive():self._module_prepare_timer.start(0)

    def _install_compatible_kernel(self):
        if self.package_panel.job or self._busy():
            self.status.setText(tr_ui('Finish the current operation and shut down the VM before installing a kernel.'));return
        from kernel_install_ui import KernelInstallDialog
        dialog=KernelInstallDialog(parent=self,busy=self._busy,catalog=self.package_panel.release)
        dialog.exec();self._refresh_module_status()

    def _prepare_optional_module(self,retry=None):
        """Prepare a compatible published download once per release/session.

        A missing or incompatible optional build never blocks the guest. Failed
        downloads fall back for this session, leaving the saved choice intact.
        """
        import module_policy,packages
        if not module_policy.requested(self.cfg.data):return False
        panel=self.package_panel
        if panel.job:return False
        entry=packages.component_entries(panel.release).get('kvm-amd')
        if (not entry or packages.compatibility('kvm-amd',entry)
                or not module_policy.unavailable(check_busy=False) or self._busy()):return False
        identity=(str(panel.store.root),entry['sha256'])
        attempts=getattr(self,'_module_download_attempts',set())
        if identity in attempts:return False
        attempts.add(identity);self._module_download_attempts=attempts
        session=panel.account.session;config=self.cfg
        self.status.setText(tr_ui('Preparing the custom KVM module for this kernel…'))
        def done(_):
            self.status.setText(tr_ui('Compatible custom KVM module ready.')+(tr_ui(' Continuing launch…') if retry else ''))
            self._refresh_all()
        def failed(error):
            panel.info.setText(tr_ui('Optional module download unavailable. Using standard KVM. ')+error)
        def resume():
            # Closing/reopening Settings or changing profiles cancels the old
            # launch intent, even if the optional download finishes afterwards.
            if (self.isVisible() and self.package_panel is panel and self.cfg is config
                    and panel.account.session is session):retry()
        panel.run(lambda progress:panel.store.download('kvm-amd',entry,progress),done,failed,session=session)
        if retry:panel.job.finished.connect(lambda:QTimer.singleShot(0,resume))
        return True

    def _capture_gpu_rom(self,slot,finished):
        panel=self.package_panel
        if panel.job or self._busy():
            self.status.setText(tr_ui('Finish the component operation or shut down the VM before reading its GPU ROM.'))
            finished(None);return
        import gpu_rom
        self.status.setText(tr_ui('Reading the selected GPU ROM…'))
        def done(path):
            finished(path)
            self.status.setText(tr_ui('GPU ROM automatically dumped and assigned: ')+path)
            if self.isVisible():
                QMessageBox.information(self,tr_ui('GPU ROM ready'),tr_ui('The GPU ROM was automatically dumped, validated and assigned.\n\n')+path)
            else:
                import checkpoint
                checkpoint.save(self)
        def failed(error):
            finished(None)
            self.status.setText(tr_ui('GPU ROM capture failed. Select a ROM manually or retry.'))
            panel.info.setText(error)
            if self.isVisible():QMessageBox.warning(self,tr_ui('GPU ROM capture failed'),error)
        panel.run(lambda progress:gpu_rom.capture(slot),done,failed)

    def _enable_local_ssh(self):
        panel = self.package_panel; tab = self.tab_paths
        if panel.job:
            self.status.setText(tr_ui('Finish the current operation before enabling local SSH.'))
            return
        import local_ssh
        tab.guest_ssh_enable.setText(tr_ui('Enabling…'))
        tab.guest_ssh_status.setText(tr_ui('Preparing local SSH. Enter your administrator password when prompted.'))
        def done(result):
            tab.guest_ssh_enable.setText(tr_ui('Local SSH enabled'))
            tab.guest_ssh_status.setText(result['message'])
            tab._refresh_guest_batch()
            self.status.setText(result['message'])
        def failed(error):
            tab.guest_ssh_enable.setText(tr_ui('Enable local SSH'))
            tab.guest_ssh_status.setText(error)
            self.status.setText(tr_ui('Local SSH setup needs attention.'))
        # SSH setup may be needed after Windows has booted; it does not change
        # the VM, its bridge, devices or kernel module and is safe while it runs.
        panel.run(lambda progress: local_ssh.request(), done, failed)

    def _create_bridge(self, name):
        panel = self.package_panel
        if panel.job or self._busy():
            self.status.setText(tr_ui('Finish the current operation and shut down the VM before changing its host network.'))
            return
        import network_bridge
        from network_config import configure
        self.status.setText(tr_ui('Creating bridge {name}… The wired connection may briefly reconnect.').format(name=name))
        self.tab_machine.net_status.setText(self.status.text())
        def done(result):
            configure(self.cfg, 'tap', result['bridge'])
            self.host['bridges'] = vmstart2.hostinfo.net_bridges()
            self.tab_machine._load_net()
            wizard = self.tab_wizard
            if wizard.step == len(wizard.steps) - 1:
                wizard.go(wizard.step)
            self._refresh_all()
            self.status.setText(result['message'])
            panel.info.setText(result['message'])
            import checkpoint
            checkpoint.save(self)
        def failed(error):
            self.status.setText(tr_ui('Bridge setup stopped. Use NAT or review the network connection.'))
            self.tab_machine.net_status.setText(error)
            panel.info.setText(error)
            if self.isVisible():
                QMessageBox.warning(self, tr_ui('Bridge setup needs attention'), error)
        panel.run(lambda progress:network_bridge.request(name), done, failed)

    def _repair_tpm(self):
        panel=self.package_panel;tab=self.tab_tpm
        if panel.job or self._busy():
            self.status.setText(tr_ui('Finish the component operation or shut down the VM before initializing TPM state.'));return
        import packages,tpm_setup
        tools=self.cfg.data.setdefault('tools',{})
        binary=tools.get('swtpm_binary','')
        state=tab.state_dir.text().strip()
        banks=tab.pcr_banks.text().strip();ek=tab.ek_algo.currentData()
        certificates=tab.chk_ekcert.isChecked() or tab.chk_platcert.isChecked()
        lock_nvram=tab.chk_lock.isChecked()
        def work(progress):
            if not binary or not Path(binary).is_file():
                release=panel.release or panel.store.check()
                entry=release['components']['tpm']
                panel.store.download('tpm',entry,progress)
            portable.prepare_tpm_workspace()
            selected=binary if binary and Path(binary).is_file() else str(portable.component_path('tpm')/'bin/swtpm')
            blob=Path(state)/'tpm2-00.permall'
            if blob.is_file():
                try:blob.read_bytes()
                except PermissionError:
                    from uiutil import sudo_command
                    command,env,available=sudo_command([sys.executable,str(ROOT/'private_tpm.py'),
                        '--repair','--state',state,'--root',str(portable.data_root()),
                        '--uid',str(os.getuid()),'--gid',str(os.getgid())],
                        'KVM Settings: restore access to existing private TPM state')
                    if not available:raise RuntimeError('Administrator access is needed to restore TPM state permissions.')
                    subprocess.run(command,env=env,check=True,timeout=90,capture_output=True)
                    blob.read_bytes()
                return selected,'Existing TPM state preserved. Checks refreshed; use the named action for any remaining issue.'
            message=tpm_setup.initialize(state,selected,banks,ek,certificates,lock_nvram)
            return selected,message
        def done(result):
            tools['swtpm_binary']=result[0]
            tab.log.setPlainText(result[1]);tab.check_attestation()
            panel.info.setText(result[1]);self.status.setText(result[1].splitlines()[0])
            self._refresh_all()
            import checkpoint
            checkpoint.save(self)
        def failed(error):
            tab.log.setPlainText(error);panel.info.setText(error)
            tab.check_attestation()
            if self.isVisible():QMessageBox.warning(self,tr_ui('TPM setup needs attention'),error)
        panel.info.setText(tr_ui('Installing / initializing private TPM state…'))
        panel.run(work,done,failed)

    def _tpm_action(self, action):
        import copy,checkpoint,tpm_actions,packages
        panel=self.package_panel;tab=self.tab_tpm
        if panel.job or self._busy():
            tab.action_status.setText(tr_ui('Finish the current operation and shut down the VM first.'));return
        previous=tpm_actions.snapshot(tab)
        input_values={k:w['edit'].text() for k,w in tab.widgets.items()}
        tools=copy.deepcopy(self.cfg.data.get('tools',{}))
        old_undo=copy.deepcopy(self.cfg.data.get('tpm_previous'))
        if action=='undo' and not old_undo:return
        def ensure_package():
            binary=portable.component_path('tpm')/'bin/swtpm'
            if not binary.is_file() or not binary.with_name('swtpm_setup').is_file():
                release=panel.release or panel.store.check();entry=release['components']['tpm']
                panel.store.download('tpm',entry,lambda a,b:None)
            portable.prepare_tpm_workspace()
        def work(progress):
            if action=='undo':
                return old_undo
            return tpm_actions.prepare(action,tools,input_values,ensure_package,panel.message.emit)
        def done(choice):
            try:
                tpm_actions.activate(tab,choice)
                if action=='undo':self.cfg.data.pop('tpm_previous',None)
                else:self.cfg.data['tpm_previous']=previous
                checkpoint.save(self)
            except Exception as error:
                tpm_actions.activate(tab,previous)
                if old_undo is None:self.cfg.data.pop('tpm_previous',None)
                else:self.cfg.data['tpm_previous']=old_undo
                failed('Could not save the new selection: '+str(error));return
            tab.check_attestation()
            message=choice['label']+' applied and saved. Ready for the next VM start.'
            tab.action_status.setText(message);self.status.setText(message)
            self._refresh_all()
        def failed(error):
            tab.action_status.setText(tr_ui('Not applied. ')+error)
            tab.log.setPlainText(error);self.status.setText(tr_ui('TPM action stopped; the previous selection is unchanged.'))
        tab.action_status.setText(tr_ui('Preparing your TPM choice…'))
        panel.run(work,done,failed)

    def _rebuild_tabs(self):
        if hasattr(self,'package_panel') and self.package_panel.job:
            raise RuntimeError('Wait for the component operation before changing profiles or loading a preset.')
        panel=getattr(self,'package_panel',None)
        for label in getattr(self,'module_warnings',[]):
            label.install_button.hide();label.install_button.deleteLater()
            label.hide();label.deleteLater()
        self.module_warnings=[]
        if panel:
            panel.setParent(self);panel.hide()
            self.package_panel=None
        super()._rebuild_tabs()
        if panel:
            account=panel.account
            panel.deleteLater();self._decorate_pages()
            self.package_panel.account=account;self.package_panel.refresh()

    def _mount_components(self,host):
        panel=getattr(self,'package_panel',None)
        if panel is None:return
        if self.tabs.currentWidget() is not self.tab_wizard:host=None
        target=host if host is not None else self.tab_paths.components_host
        panel.setParent(target)
        target.layout().insertWidget(0,panel,1)
        panel.show()

    def _components_ready(self):
        import packages
        panel=self.package_panel
        if panel.job:
            panel.info.setText(tr_ui('Please wait for component installation to finish.'));return False
        required=['baseline','qemu','ovmf','opencore' if self.profile_id=='macos' else 'tpm']
        # The custom module is optional. Its preference survives unsupported
        # kernels and a matching build is prepared automatically at launch.
        missing=[name for name in required if not packages.installed(name)]
        if missing:
            panel.info.setText(tr_ui('Install / download missing components before continuing: ')+', '.join(missing));return False
        portable.prepare_firmware();portable.prepare_tpm_workspace()
        return True

    def _can_replace_profile(self):
        if getattr(self,'_launch_waiting',False):
            self.status.setText(tr_ui('Finish or cancel the current launch operation before changing profiles.'))
            return False
        if hasattr(self,'package_panel') and self.package_panel.job:
            self.status.setText(tr_ui('Wait for the component operation before changing profiles or loading a preset.'))
            return False
        return True

    def switch_profile(self,key):
        if not self._can_replace_profile():
            self.profile_buttons[self.profile_id].setChecked(True)
            return
        super().switch_profile(key)
        if not self.cfg.data.get('wizard',{}).get('complete'):
            self._select_tab_by_name('Wizard')

    def load_preset(self):
        if self._can_replace_profile():super().load_preset()

    def reset_template(self):
        if self._can_replace_profile():super().reset_template()

    def reset_defaults(self):
        if self._can_replace_profile():super().reset_defaults()

    def revert_session(self):
        if self._can_replace_profile():super().revert_session()

    def _busy(self):
        if virtual_gpu.service_active():return True
        for panel in (self.tab_virtual,self.tab_dual,self.tab_split):
            if getattr(panel,'_submitting',False) or time.monotonic()<getattr(panel,'_submission_deadline',0):return True
            if supervisor_active(virtual_gpu.status(panel.run)):return True
        return False

    def _remember_launch_changed(self,enabled):
        import launch_permission,launch_wait
        try:
            if not enabled and launch_permission.helper().is_file():
                # The broker can revoke only this account's own permission.
                try:launch_wait.run(launch_permission.forget,self)
                except RuntimeError as error:
                    if 'not installed' not in str(error) and 'No such file' not in str(error):raise
            launch_permission.preference(enabled)
            self.remember_launch.blockSignals(True);self.remember_launch.setChecked(enabled);self.remember_launch.blockSignals(False)
            self.status.setText(tr_ui('Your next launch will approve this VM setup.') if enabled else tr_ui('Remembered VM launch access is off.'))
        except Exception as error:
            self.remember_launch.blockSignals(True);self.remember_launch.setChecked(True);self.remember_launch.blockSignals(False)
            QMessageBox.warning(self,tr_ui('VM launch permission'),str(error))

    def _ready(self,retry=None,mode=None):
        if getattr(self,'_launch_waiting',False):return False
        import launch_permission,launch_wait
        launch_permission.reset()
        import kernel_install
        if kernel_install.active():
            QMessageBox.information(self,tr_ui('Kernel setup is running'),tr_ui('Wait for compatible-kernel installation to finish before launching a VM.'));return False
        if not self.cfg.data.get('wizard',{}).get('complete'):
            self._select_tab_by_name('Wizard')
            QMessageBox.information(self,tr_ui('Complete setup'),tr_ui('Finish the setup wizard for this profile before starting a VM.'));return False
        if self.package_panel.job:
            QMessageBox.information(self,tr_ui('Components are busy'),tr_ui('Wait for component installation to finish.'));return False
        panel=self.package_panel;config=self.cfg
        def resume():
            # Resume only the launch that requested login, while its editor is
            # still open on the same profile. Sign-in also checks the session.
            if self.isVisible() and self.package_panel is panel and self.cfg is config:retry()
        if not panel.require_account(after=resume if retry else None):return False
        if self._prepare_optional_module(retry):return False
        self._refresh_module_status()
        import module_policy
        settings=self.cfg.data.get('tools',{})
        if module_policy.requested(self.cfg.data) and not module_policy.unavailable():
            try:
                from module_tool import check
                args=shlex.split(settings.get('kvm_build_args',''))
                if args==['--build-only']:
                    raise RuntimeError('Published modules are prebuilt. To compile locally, select your own build script in Paths & Tools.')
                else:check(portable.data_root())
            except Exception as error:
                QMessageBox.warning(self,tr_ui('Custom module unavailable'),str(error));return False
        if not super()._before_mac_launch():return False
        import editions
        token=''
        if editions.selected()=='xetallic':
            try:
                self.status.setText(tr_ui('Checking your Echo account…'))
                launch_wait.run(self.package_panel.account.check,self)
                token=self.package_panel.account.token
            except Exception as error:
                QMessageBox.warning(self,tr_ui('Echo sign-in'),str(error));return False
            finally:self.package_panel.refresh_account()
        if mode=='virtual' and self.cfg.profile=='windows' and self.remember_launch.isChecked():
            try:
                launch_permission.authorize(self.cfg,self,token)
                self.status.setText(tr_ui('This VM setup has remembered launch access. Other sudo commands are unchanged.'))
                return True
            except Exception as error:
                QMessageBox.warning(self,tr_ui('VM launch permission'),str(error));return False
        # Existing launch routines use sudo -n after this one explicit prompt.
        # Unchecked/other launch modes retain normal administrator authentication.
        from uiutil import sudo_command
        command,environment,available=sudo_command(['true'],'KVM Settings: launch a virtual machine')
        if not available:
            QMessageBox.warning(self,tr_ui('Administrator access'),tr_ui('The desktop password prompt is unavailable.'));return False
        try:
            import launch_wait
            self.status.setText(tr_ui('Waiting for administrator authentication…'))
            reply=launch_wait.run(lambda:subprocess.run(command,env=environment,capture_output=True,text=True,timeout=120),self)
        except Exception as error:
            QMessageBox.warning(self,tr_ui('Administrator access'),str(error));return False
        if reply.returncode:
            self.status.setText(tr_ui('Launch cancelled: administrator access was not granted.'))
            return False
        if editions.selected()=='xetallic':
            self.status.setText(tr_ui('Checking your Echo account…'));QApplication.processEvents()
            try:
                reply=launch_wait.run(lambda:subprocess.run(['sudo','-n',sys.executable,str(ROOT/'runtime_access.py'),str(portable.data_root())],
                    input=json.dumps({'token':token}),capture_output=True,text=True,timeout=30),self)
                if reply.returncode:raise RuntimeError(reply.stderr.strip() or 'Could not prepare the VM launch session.')
            except Exception as error:
                QMessageBox.warning(self,tr_ui('Echo sign-in'),str(error));return False
            finally:self.package_panel.refresh_account()
        return True

    def _launch(self,dry):
        if not dry and not self._ready(lambda:self._launch(False)):return
        return super()._launch(dry)

    def _test_run(self):
        if self._ready(self._test_run):return super()._test_run()

    def _wizard_finished(self):
        if self.save_session(quiet=True):
            self.status.setText(tr_ui('Setup saved. Choose a GPU launch mode to continue.'))
            self._select_tab_by_name('Virtual GPU')

    def _open_wizard(self):
        self._select_tab_by_name('Wizard')
        self.tab_wizard.btn_next.setFocus()

    def closeEvent(self,event):
        if getattr(self,'_launch_waiting',False):
            self.status.setText(tr_ui('Finish or cancel the administrator prompt before closing KVM Settings.'))
            event.ignore();return
        self.package_panel.end_account_session()
        import checkpoint
        focus=QApplication.focusWidget()
        if focus:focus.clearFocus()
        try:checkpoint.save(self)
        except Exception as error:checkpoint.recover(self,error)
        self.saved_setup = self.setup_revision()
        self.set_editor_polling(False)
        event.accept()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--smoke-dir',type=Path)
    parser.add_argument('--preload',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if not args.smoke_dir and not os.environ.get('HYPRLAND_INSTANCE_SIGNATURE'):
        raise SystemExit('KVM Settings belongs to the Xetal Hyprland session.')
    if args.smoke_dir:
        args.smoke_dir.mkdir(parents=True,exist_ok=True)
        os.environ['XETAL_KVM_DATA']=str(args.smoke_dir/'private-data')
        # The backend captured its paths during import; smoke is launched with
        # XETAL_KVM_DATA set by the fixture runner before importing this module.
        if Path(vmstart2.LAST_STATE).parent!=portable.data_root():
            os.execv(sys.executable,[sys.executable,__file__,*sys.argv[1:]])
    app=QApplication(sys.argv[:1]);app.setApplicationName('xetal-kvm-settings');app.setDesktopFileName('xetal-kvm-settings')
    server=None
    if not args.smoke_dir:
        session=Path(os.environ['XDG_RUNTIME_DIR'])/'hypr'/os.environ['HYPRLAND_INSTANCE_SIGNATURE']
        address=str(session/'kvm-settings.sock')
        start_lock=Path(address+'.startup-lock').open('a');fcntl.flock(start_lock,fcntl.LOCK_EX)
        if send(address, b'{"preload":true}\n' if args.preload else b'{}\n', confirm=True):
            return 0
        lifetime=QLocalSocket(app);lifetime.connectToServer(str(session/'.socket2.sock'))
        if not lifetime.waitForConnected(1000):return 1
        lifetime.readyRead.connect(lambda:lifetime.readAll())
        QLocalServer.removeServer(address)
        server=QLocalServer(app);server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not server.listen(address):raise RuntimeError(server.errorString())
        app.setQuitOnLastWindowClosed(False)
    portable.prepare(runtime_assets=not args.preload)
    desktop_theme.install(app,backend_theme.build_stylesheet('#65d5cb'))
    wheel_guard.install(app)
    def new_editor():
        editor = KVMSettings()
        app.aboutToQuit.connect(editor.package_panel.end_account_session)
        return editor
    window=new_editor()
    if server:
        start_lock.close()
        window.set_editor_polling(False)
        bootstrap = QTimer(app)
        bootstrap.setSingleShot(True)
        bootstrap.timeout.connect(lambda: window.package_panel.bootstrap() if window.isVisible() and not window.package_panel.job else None)

        def reveal():
            nonlocal window
            if not window.isVisible():
                if not window.package_panel.job and window.saved_setup != window.setup_revision():
                    # A preset or an externally edited session changed during standby.
                    window.deleteLater()
                    window = new_editor()
                window.set_editor_polling(True)
                window.show_for_session()
                bootstrap.start(100)
            elif window.isMinimized():
                window.showNormal()

        def release_if_idle():
            if not window.isVisible() and not window.package_panel.job and not app.activeModalWidget():
                server.close()
                app.quit()

        def read_peer(peer):
            def receive():
                if peer.bytesAvailable()>1024:peer.disconnectFromServer();return
                if not peer.canReadLine():return
                line = bytes(peer.readLine())
                peer.write(b'ok\n')
                peer.disconnectFromServer()
                try: request = json.loads(line)
                except ValueError: return
                if not isinstance(request, dict): return
                if request.get('release_if_idle'):
                    QTimer.singleShot(100,release_if_idle)
                    return
                if request.get('preload'): return
                reveal()
                window.raise_();window.activateWindow()
                subprocess.Popen(['hyprctl','dispatch','focuswindow','class:^(xetal-kvm-settings)$'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            peer.readyRead.connect(receive);peer.disconnected.connect(peer.deleteLater)
            receive()
        def incoming():
            while server.hasPendingConnections():
                read_peer(server.nextPendingConnection())
        server.newConnection.connect(incoming)
        QTimer.singleShot(0,incoming)
        def session_ended():
            server.close()
            window.package_panel.end_account_session()
            if window.isVisible():
                window.hide()
                import checkpoint
                try:checkpoint.save(window)
                except Exception as error:checkpoint.recover(window,error)
            if window.package_panel.job:window.package_panel.job.finished.connect(app.quit)
            else:app.quit()
        lifetime.disconnected.connect(session_ended)
        if lifetime.state()==QLocalSocket.LocalSocketState.UnconnectedState:
            QTimer.singleShot(0,session_ended)
    if args.smoke_dir:
        window.resize(1700,980);window.show()
        def capture():
            output={'windows':[],'macos':[]}
            for profile in ('windows','macos'):
                window.switch_profile(profile)
                for index in range(window.tabs.count()):
                    if window.tabs.isTabVisible(index):
                        window.tabs.setCurrentIndex(index);app.processEvents()
                        output[profile].append(window.tabs.tabText(index))
                for name in ('Wizard','Paths & Tools','Virtual GPU'):
                    window._select_tab_by_name(name);app.processEvents()
                    window.grab().save(str(args.smoke_dir/(profile+'-'+name.split()[0]+'.png')))
            (args.smoke_dir/'inventory.json').write_text(json.dumps(output,indent=2))
            app.quit()
        QTimer.singleShot(300,capture)
    elif not args.preload:
        reveal()
    result=app.exec()
    if server:
        lifetime.disconnected.disconnect(session_ended)
        server.close()
    # Dispose Qt-owned children while the application and Python wrappers are
    # still alive (especially reparented component panels after profile changes).
    window.tabs.blockSignals(True)
    window.tab_wizard.blockSignals(True)
    window.deleteLater()
    app.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    return result


if __name__=='__main__':raise SystemExit(main())
