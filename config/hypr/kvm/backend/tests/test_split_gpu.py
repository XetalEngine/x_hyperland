"""Exercise NVIDIA VF selection and rollback using a private PCI/driver fixture."""

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock

import pytest

KVM = Path(__file__).resolve().parents[2]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path[:0] = [str(KVM), str(KVM / "backend/lib")]
from model import VMConfig
import split_gpu as split
from split_gpu import pci, vg

PF = "0000:01:00.0"
VF = "0000:01:00.4"


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value)


@pytest.fixture
def host(tmp_path, monkeypatch):
    for key, subdir in (("SYS", "sys"), ("PROC", "proc"), ("DEV", "dev"), ("PCI", "sys/bus/pci/devices")):
        root = tmp_path / subdir
        root.mkdir(parents=True, exist_ok=True)
        monkeypatch.setattr(pci, key, root)
    driver = tmp_path / "drivers/nvidia"
    driver.mkdir(parents=True)
    for slot, product in ((PF, "0x2684"), (VF, "0x26b5")):
        path = pci.PCI / slot
        for key, value in dict(vendor="0x10de", device=product, subsystem_vendor="0x10de",
                               subsystem_device="0x1234", **{"class": "0x030000"}).items():
            write(path / key, value)
        (path / "driver").symlink_to(driver)
    pf, vf = pci.PCI / PF, pci.PCI / VF
    (vf / "physfn").symlink_to(pf)
    (pf / "virtfn0").symlink_to(vf)
    group = tmp_path / "iommu_groups/37"
    (group / "devices").mkdir(parents=True)
    (group / "devices" / VF).symlink_to(vf)
    (vf / "iommu_group").symlink_to(group)
    write(vf / "power/control", "auto\n")
    write(vf / "nvidia/current_vgpu_type", "0\n")
    write(vf / "nvidia/creatable_vgpu_types", "ID  : vGPU Name\n942 : NVIDIA RTX6000-Ada-2Q\n"
                                               "nvidia-945 NVIDIA RTX6000-Ada-8Q\n")
    write(vf / "nvidia/supported_vgpu_types", "945 : NVIDIA RTX6000-Ada-8Q\n")
    write(pci.PROC / "driver/nvidia/gpus" / PF / "information", "Model:\tNVIDIA GeForce RTX 4090\n")
    monkeypatch.setattr(vg, "pci_class", lambda slot: 3 if slot in (PF, VF) else None)
    return vf


@pytest.fixture
def cfg(host):
    data = json.loads((KVM / "defaults/windows.json").read_text())
    cfg = VMConfig(data)
    cfg.data["split_gpu"] = split.discover()[PF][1][VF].selection(945)
    return cfg


def test_discovery_reads_only_real_vfs_and_driver_offers(host, cfg):
    name, functions = split.discover()[PF]
    assert name == "NVIDIA GeForce RTX 4090"
    assert list(functions) == [VF]
    assert functions[VF].profiles == {942: "NVIDIA RTX6000-Ada-2Q", 945: "NVIDIA RTX6000-Ada-8Q"}
    assert not functions[VF].issue
    with pytest.raises(ValueError, match="unavailable"):
        split.selected(dict(cfg.data["split_gpu"], vf=PF))
    with pytest.raises(ValueError, match="profile"):
        split.selected(dict(cfg.data["split_gpu"], profile=99999))
    (host / "physfn").unlink()
    assert split.discover()[PF][1] == {}


@pytest.mark.parametrize("change,reason", [
    ("driver", "driver"), ("group", "IOMMU group"), ("identity", "changed"),
    ("profile", "unavailable"), ("missing", "virtual function")])
def test_unavailable_or_changed_hardware_never_falls_back(host, cfg, change, reason):
    if change == "driver":
        (host / "driver").unlink()
        (host / "driver").symlink_to(host.parent / "vfio-pci")
    elif change == "group":
        (host / "iommu_group/devices" / PF).symlink_to(pci.PCI / PF)
    elif change == "identity":
        write(host / "device", "0x9999")
    elif change == "profile":
        write(host / "nvidia/current_vgpu_type", "942")
    else:
        (pci.PCI / PF / "virtfn0").unlink()
    with pytest.raises(ValueError, match=reason):
        split.prepare(cfg)


def test_plan_preserves_guest_and_only_attaches_one_vf(host, cfg):
    cfg.data["virtual_gpu"].update(keep_pci=True, keep_usb=True, uefi_resolution=True)
    cfg.objects.append(dict(_raw="input-linux,id=host-mouse,evdev=/dev/input/event2"))
    before = copy.deepcopy(cfg.data)
    plan = split.prepare(cfg)
    assert cfg.data == before
    assert (host / "power/control").read_text().strip() == "auto"
    assert (host / "nvidia/current_vgpu_type").read_text().strip() == "0"
    vm = VMConfig(plan["config"])
    for field in ("cpu", "smp", "blockdevs"):
        assert vm.data[field] == before[field]
    assert vm.simple["uuid"] == cfg.simple["uuid"]
    assert vm.simple["tpmdev"] == cfg.simple["tpmdev"]
    assert vm.simple["rtc"] == cfg.simple["rtc"]
    assert plan["firmware_display"] is None
    assert plan["argv"] == vm.to_argv(True) + ["-S"]
    assert not any(d["driver"] == "usb-host" for d in vm.devices)
    assert not any("input-linux" in str(obj) for obj in vm.objects)
    vf, = [d for d in vm.devices if d["driver"].startswith("vfio")]
    assert vf["host"] == VF
    root, = [d for d in vm.devices if d.get("id") == vf["bus"]]
    assert (root["driver"], root["bus"]) == ("pcie-root-port", "pcie.0")
    assert any(d.get("driver") == "VGA" for d in vm.devices)
    assert split.Runtime(plan).check_passthrough().vf == VF
    plan["argv"].extend(["-device", "vfio-pci,host=" + PF])
    with pytest.raises(RuntimeError, match="plan changed"):
        split.Runtime(plan).check_passthrough()


@pytest.mark.parametrize("setting,message", [("macos", "Windows"), ("i440fx", "Q35"), ("bios", "UEFI")])
def test_incompatible_guest_rejected(cfg, setting, message):
    if setting == "macos":
        cfg.data["_meta"]["profile"] = "macos"
    elif setting == "i440fx":
        cfg.data["machine"]["type"] = "i440fx"
    else:
        del cfg.data["machine"]["opts"]["pflash0"]
    with pytest.raises(ValueError, match=message):
        split.prepare(cfg)


@pytest.mark.parametrize("preassigned,fail", [(False, False), (False, True), (True, False)])
def test_scoped_vf_setup_and_cleanup(host, cfg, monkeypatch, tmp_path, preassigned, fail):
    profile = host / "nvidia/current_vgpu_type"
    power = host / "power/control"
    if preassigned:
        write(profile, "945")
        write(host / "nvidia/creatable_vgpu_types", "ID : vGPU Name\n")
        write(power, "on")
    proc = Mock()
    spawned = []

    def start(_self):
        spawned.append(True)
        assert profile.read_text().strip() == "945" and power.read_text().strip() == "on"
        if fail:
            raise OSError("QEMU unavailable")
        return proc

    monkeypatch.setattr(split.virtual_runtime.Runtime, "spawn_guest", start)
    runtime = split.Runtime(split.prepare(cfg, workdir=str(tmp_path)))
    if fail:
        with pytest.raises(OSError, match="QEMU unavailable"):
            runtime.spawn_guest()
    else:
        assert runtime.spawn_guest() is proc
    assert spawned == [True]
    if preassigned:
        assert runtime.cleanup_actions == []
        assert not (tmp_path / "vf-before.json").exists()
    else:
        record = json.loads((tmp_path / "vf-before.json").read_text())
        assert record["original"] == {"power/control": "auto", "nvidia/current_vgpu_type": "0"}
        assert record["selection"] == cfg.data["split_gpu"]
    assert runtime.cleanup() == []
    assert profile.read_text().strip() == ("945" if preassigned else "0")
    assert power.read_text().strip() == ("on" if preassigned else "auto")
    assert pci.driver(PF) == pci.driver(VF) == "nvidia"


def test_large_vf_bar_uses_firmware_hint_only_for_this_boot(host, cfg):
    assert "-fw_cfg" not in split.prepare(cfg)["argv"]
    write(host / "resource", "0 0 0\n0x400000000 0x7ffffffff 0x220c\n")
    hint = "name=opt/ovmf/X-PciMmio64Mb,string=65536"
    plan = split.prepare(cfg)
    assert plan["argv"][-3:] == ["-fw_cfg", hint, "-S"]
    assert split.Runtime(plan).check_passthrough().vf == VF
    assert "fw_cfg" not in cfg.simple
    cfg.simple["fw_cfg"] = hint.replace("65536", "131072")
    cfg.data["order"].append(["fw_cfg", None])
    command = split.prepare(cfg)["argv"]
    assert command.count("-fw_cfg") == 1 and cfg.simple["fw_cfg"] in command


def test_partial_profile_setup_failure_restores_power(host, cfg, monkeypatch, tmp_path):
    runtime = split.Runtime(split.prepare(cfg, workdir=str(tmp_path)))
    profile = host / "nvidia/current_vgpu_type"
    original_write = Path.write_text

    def reject_type(path, text, *args, **kwargs):
        if path == profile and text == "945\n":
            raise OSError("profile allocation failed")
        return original_write(path, text, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", reject_type)
    with pytest.raises(OSError, match="allocation failed"):
        runtime.spawn_guest()
    assert runtime.cleanup() == []
    assert (host / "power/control").read_text().strip() == "auto"
    assert profile.read_text().strip() == "0"


def test_busy_vfio_is_refused_even_with_preconfigured_profile(host, cfg, monkeypatch):
    write(host / "nvidia/current_vgpu_type", "945")
    node = pci.DEV / "vfio/37"
    write(node, "")
    user = pci.PROC / "817"
    write(user / "comm", "other-qemu")
    (user / "fd").mkdir()
    (user / "fd/7").symlink_to(node)
    start = Mock()
    monkeypatch.setattr(split.virtual_runtime.Runtime, "spawn_guest", start)
    with pytest.raises(RuntimeError, match="other-qemu"):
        split.Runtime(split.prepare(cfg)).spawn_guest()
    assert not start.called
    assert (host / "power/control").read_text().strip() == "auto"


def test_host_render_client_can_keep_using_nvidia_during_shared_launch(host, cfg):
    node = pci.DEV / "nvidia0"
    write(node, "")
    user = pci.PROC / "901"
    write(user / "comm", "Hyprland")
    write(user / "maps", "")
    (user / "fd").mkdir()
    (user / "fd/3").symlink_to(node)
    assert pci.device_users([PF])[0] == ["Hyprland (PID 901)"]
    assert pci.device_users([VF]) == ([], True)
    physical_gpus = pci.discover(audio=False, inspect_users=False)
    assert [dev["slot"] for dev in physical_gpus] == [PF]
    assert not physical_gpus[0]["available"]
    assert any("SR-IOV" in reason for reason in physical_gpus[0]["reasons"])


def test_restore_leaves_an_intervening_assignment_alone(host, cfg, monkeypatch, tmp_path):
    monkeypatch.setattr(split.virtual_runtime.Runtime, "spawn_guest", lambda _self: Mock())
    runtime = split.Runtime(split.prepare(cfg, workdir=str(tmp_path)))
    runtime.spawn_guest()
    write(host / "nvidia/current_vgpu_type", "942")
    assert runtime.cleanup()
    assert (host / "nvidia/current_vgpu_type").read_text() == "942"
    assert (host / "power/control").read_text().strip() == "on"


def test_submission_uses_shared_unit_and_separate_run_record(cfg, tmp_path, monkeypatch):
    import launch_permission
    monkeypatch.setattr(vg, "service_active", lambda: False)
    monkeypatch.setattr(vg.launcher, "RUN_DIR", str(tmp_path))
    monkeypatch.setattr(vg.tempfile, "tempdir", str(tmp_path))
    remembered = Mock(side_effect=AssertionError("Virtual GPU permission cannot submit a Split GPU VM"))
    monkeypatch.setattr(launch_permission, "launch", remembered)
    runner = Mock(return_value=subprocess.CompletedProcess([], 0, "", ""))
    monkeypatch.setattr(vg.subprocess, "run", runner)
    run = split.launch(cfg)
    argv = runner.call_args.args[0]
    assert argv[argv.index("--unit") + 1] == vg.UNIT
    assert Path(argv[-2]).name == "split_gpu.py"
    assert json.loads(Path(argv[-1]).read_text())["vf_selection"] == cfg.data["split_gpu"]
    assert split.current_run() == run
    assert vg.current_run() == {}
    assert not remembered.called
    monkeypatch.setattr(vg, "service_active", lambda: True)
    with pytest.raises(RuntimeError, match="already running"):
        split.launch(cfg)


def test_preflight_uses_vendor_driver_and_requires_both_qemu_devices(host, cfg, monkeypatch):
    common = Mock(return_value=[])
    monkeypatch.setattr(vg, "preflight", common)
    monkeypatch.setattr(vg, "capabilities", lambda _: {"devices": {"pcie-root-port"}})
    plan = split.prepare(cfg)
    checks = split.preflight(plan)
    common.assert_called_once_with(plan, nvidia_vf=VF)
    assert ("error", "This QEMU build has no vfio-pci device.") in checks
    assert any("8Q" in message for _, message in checks)
    assert (host / "nvidia/current_vgpu_type").read_text().strip() == "0"


def test_runtime_entry_rejects_missing_vf_before_starting_resources(cfg, tmp_path):
    # The saved fixture VF exists only in this process. A fresh supervisor on
    # the real host must reject the plan before allocating RAM or starting QEMU.
    # Use a deliberately absent PF even on test runners with actual VFs.
    plan = split.prepare(cfg, workdir=str(tmp_path))
    plan["vf_selection"]["pf"] = "absent-host-gpu"
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan))
    reply = subprocess.run([sys.executable, "-EBs", split.__file__, str(path)],
                           capture_output=True, text=True, cwd=tmp_path, timeout=10)
    assert reply.returncode != 0
    status = json.loads((tmp_path / "status.json").read_text())
    assert status["state"] == "failed" and "virtual function is unavailable" in status["message"]
    assert "Starting QEMU" not in (tmp_path / "output.log").read_text()


@pytest.fixture(scope="session")
def qt_app():
    from PyQt6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_launch_button_honors_authentication_and_controls_only_its_guest(cfg, qt_app, tmp_path, monkeypatch):
    from tabs_split import SplitGPUTab
    monkeypatch.setattr(split, "current_run", lambda: {})
    monkeypatch.setattr(vg, "preflight", lambda plan, *, nvidia_vf: [])
    monkeypatch.setattr(vg, "capabilities", lambda _: {"devices": {"pcie-root-port", "vfio-pci"}})
    run = dict(workdir=str(tmp_path), qmp="fixture.sock", options=vg.options(cfg))
    launch = Mock(return_value=run)
    viewer, control = Mock(), Mock()
    monkeypatch.setattr(split, "launch", launch)
    monkeypatch.setattr(vg, "open_viewer", viewer)
    monkeypatch.setattr(vg, "control", control)
    state = {"state": "pending"}
    monkeypatch.setattr(vg, "status", lambda record: dict(state) if record == run else {})
    panel = SplitGPUTab(cfg)
    panel.before_launch = Mock(return_value=False)
    panel.btn_launch.click()
    panel.before_launch.assert_called_once()
    launch.assert_not_called()
    panel.before_launch.return_value = True
    panel.btn_launch.click()
    launch.assert_called_once_with(cfg)
    assert panel.run == run and not panel.btn_launch.isEnabled() and not panel.console.isEnabled()
    state.update(state="running", pid=os.getpid(), process_start=Path("/proc/self/stat").read_text().split()[21])
    panel._poll()
    viewer.assert_called_once_with(run["options"], remember_size=run["options"]["remember_console_size"])
    assert panel.console.isEnabled() and not panel.devices.isEnabled()
    panel.shutdown.click()
    control.assert_called_once_with(run, "system_powerdown")
    state.update(state="stopped")
    panel._poll()
    assert panel.btn_launch.isEnabled() and not panel.shutdown.isEnabled()
    panel.deleteLater()


def test_windows_sidebar_and_preset_round_trip(host, cfg, monkeypatch, tmp_path, qt_app):
    from navigation import PageNavigation
    from tabs_split import SplitGPUTab
    monkeypatch.setattr("navigation.SHOW_SPLIT_GPU", True)
    monkeypatch.setattr(vg.launcher, "RUN_DIR", str(tmp_path))
    nav = PageNavigation()
    nav.set_profile("windows")
    item = nav.items["Split GPU"]
    assert nav.list.row(item) == nav.list.row(nav.items["Single GPU"]) + 1
    assert not item.icon().isNull() and not item.isHidden()
    chosen = []
    nav.activated.connect(chosen.append)
    nav.split_button.click()
    assert chosen == ["Split GPU"]
    nav.search.setText("sr-iov")
    assert not item.isHidden()
    nav.set_profile("macos")
    assert item.isHidden()
    del cfg.data["split_gpu"]
    panel = SplitGPUTab(cfg)
    assert not panel.btn_launch.isEnabled() and "split_gpu" not in cfg.data
    panel.function.setCurrentIndex(panel.function.findData(VF))
    panel.profile.setCurrentIndex(panel.profile.findData(945))
    assert panel.btn_launch.isEnabled()
    preset = tmp_path / "test.json"
    cfg.save(str(preset))
    loaded = VMConfig.load(preset)
    reopened = SplitGPUTab(loaded)
    assert reopened.profile.currentData() == 945 and reopened.btn_launch.isEnabled()
    before = copy.deepcopy(loaded.data)
    (pci.PCI / PF / "virtfn0").unlink()
    reopened.refresh_gpus()
    assert loaded.data == before and not reopened.btn_launch.isEnabled()
    assert "unavailable" in reopened.device_state.text()
    for widget in (panel, reopened, nav):
        widget.deleteLater()
    qt_app.processEvents()
