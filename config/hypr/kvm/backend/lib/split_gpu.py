"""Windows vGPU attachment using NVIDIA's SR-IOV VFIO interface on a prepared host."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import gpu_inventory as pci
import virtual_gpu as vg
import virtual_runtime
from model import VMConfig


@dataclass
class Function:
    pf: str
    vf: str
    identity: dict
    group: str
    current: int
    profiles: dict
    issue: str

    def selection(self, profile):
        return dict(pf=self.pf, vf=self.vf, identity=self.identity, profile=profile)


def _profiles(path):
    result = {}
    for line in pci.read(path).splitlines():
        match = re.fullmatch(r"\s*(?:nvidia-)?([1-9][0-9]*)(?:(?:\s*:\s*|\s+)(.*?))?\s*", line)
        if match:
            number = int(match[1])
            result[number] = match[2] or f"Profile {number}"
    return result


def _function(pf, vf):
    path = pci.PCI / vf
    nvidia = path / "nvidia"
    current = pci.read(nvidia / "current_vgpu_type")
    current = int(current) if current.isascii() and current.isdigit() else -1
    offered = _profiles(nvidia / "creatable_vgpu_types")
    if current > 0:
        names = _profiles(nvidia / "supported_vgpu_types")
        offered = {current: names.get(current) or offered.get(current) or f"Profile {current}"}
    identity = {"pf": pci.identity(pf), "vf": pci.identity(vf)}
    group = pci.group(vf)
    issue = ""
    if (pci.driver(pf) != "nvidia" or pci.driver(vf) != "nvidia"
            or identity["vf"]["vendor"] != "0x10de"):
        issue = "Both the host GPU and its virtual function must use the NVIDIA vGPU driver."
    elif not all(identity["pf"].values()) or not all(identity["vf"].values()):
        issue = "Cannot verify the hardware identity of this virtual function."
    elif not group.isdecimal() or pci.group_members(vf) != [vf]:
        issue = "This virtual function needs its own IOMMU group."
    elif current < 0:
        issue = "The NVIDIA driver has not exposed its vGPU profile interface on this function."
    elif not offered:
        issue = "The NVIDIA driver currently offers no available profile on this function."
    return Function(pf, vf, identity, group, current, offered, issue)


def discover():
    """Read-only inventory. Require both links between an NVIDIA display PF and each VF."""
    cards = {}
    for path in sorted(pci.PCI.glob("*")):
        if ((path / "physfn").is_symlink() or pci.pci_class(path.name) >> 16 != 3
                or pci.read(path / "vendor") != "0x10de"):
            continue
        info = pci.read(pci.PROC / "driver/nvidia/gpus" / path.name / "information")
        model = re.search(r"^Model:\s*(.+)$", info, re.MULTILINE)
        functions = {}
        for link in path.glob("virtfn[0-9]*"):
            if not link.is_symlink():
                continue
            target = link.resolve()
            vf = target.name
            if ((pci.PCI / vf).resolve() != target or not (target / "physfn").is_symlink()
                    or (target / "physfn").resolve() != path.resolve()):
                continue
            functions[vf] = _function(path.name, vf)
        cards[path.name] = (model[1].strip() if model else "NVIDIA GPU", functions)
    return cards


def selected(selection):
    if not isinstance(selection, dict):
        raise ValueError("Choose a virtual function and a vGPU profile.")
    card = discover().get(selection.get("pf"))
    function = card and card[1].get(selection.get("vf"))
    if not function:
        raise ValueError("The selected NVIDIA virtual function is unavailable. Refresh the device list.")
    if function.issue:
        raise ValueError(function.issue)
    if selection.get("identity") != function.identity:
        raise ValueError("The selected GPU has changed. Select the virtual function again.")
    profile = selection.get("profile")
    if type(profile) is not int or profile not in function.profiles:
        raise ValueError("That vGPU profile is unavailable on this function. Refresh the device list.")
    return function


def _argv(vm, vf):
    argv = vm.to_argv(True)
    # OVMF needs more PCI MMIO space for a VF with a large BAR1. Supply
    # upstream's boot-time hint while respecting an explicit preset override.
    resources = pci.read(pci.PCI / vf / "resource").splitlines()
    if len(resources) >= 2:
        fields = resources[1].split()
        if len(fields) == 3:
            start, end = (int(value, 16) for value in fields[:2])
            mmio = "name=opt/ovmf/X-PciMmio64Mb"
            if end - start + 1 >= 16 * 1024**3 and not any(
                    flag == "-fw_cfg" and mmio in value.split(",") for flag, value in zip(argv, argv[1:])):
                argv.extend(["-fw_cfg", mmio + ",string=65536"])
    return argv + ["-S"]


def prepare(cfg, workdir="/tmp/vmstart2-split-preview", token="preview"):
    if cfg.profile != "windows":
        raise ValueError("Split GPU requires a Windows preset.")
    machine = cfg.data.get("machine", {})
    if not re.fullmatch(r"(?:pc-)?q35(?:-[\w.-]+)?", machine.get("type", "")):
        raise ValueError("Split GPU requires the Q35 machine type.")
    if not (machine.get("opts", {}).get("pflash0") or "if=pflash" in cfg.simple.get("drive", "")
            or re.search(r"ovmf|edk2", cfg.simple.get("bios", ""), re.I)):
        raise ValueError("Select OVMF / UEFI firmware for this Windows preset.")
    if any(flag in cfg.simple for flag in ("device", "object", "chardev", "readconfig")):
        raise ValueError("Use structured device settings for Split GPU.")
    choice = cfg.data.get("split_gpu")
    function = selected(choice)
    plan = vg.prepare(cfg, dict(keep_usb=False, keep_pci=False, input=True, uefi_resolution=False),
                      workdir, token)
    vm = VMConfig(plan["config"])
    vm.data["machine"].setdefault("opts", {})["i8042"] = "on"
    for obj in vm.objects:
        if (obj.get("qom-type") or vg._spec(obj.get("_raw", ""), "qom-type").get("qom-type")) == "input-linux":
            obj["_disabled"] = True
    vm.compact()
    if any(str(d.get("driver", "")).startswith("vfio") for d in vm.devices):
        raise ValueError("The preset contains an unsupported inherited VFIO device.")
    ids = {d.get("id") for d in vm.devices + vm.objects + vm.data.get("chardevs", [])}
    chassis = {int(str(d["chassis"]), 0) for d in vm.devices if "chassis" in d}
    number = next((n for n in range(1, 256) if n not in chassis and f"split-root-{n}" not in ids), None)
    if number is None:
        raise ValueError("No PCIe root port is available for the virtual function.")
    root = f"split-root-{number}"
    vm.devices.append(dict(driver="pcie-root-port", bus="pcie.0", id=root, chassis=number))
    vm.devices.append(dict(driver="vfio-pci", host=function.vf, bus=root))
    # Retain clock/drift settings alongside Windows' local-time RTC.
    rtc = [part for part in vm.simple.get("rtc", "").split(",") if part and not part.startswith("base=")]
    vm.simple["rtc"] = ",".join(["base=localtime", *rtc])
    if ["rtc", None] not in vm.data["order"]:
        vm.data["order"].append(["rtc", None])
    plan.update(mode="split", vf_selection=function.selection(choice["profile"]), group=function.group,
                root_port=root, argv=_argv(vm, function.vf))
    return plan


def preflight(plan):
    function = selected(plan["vf_selection"])
    checks = vg.preflight(plan, nvidia_vf=function.vf)
    if not any(level == "error" for level, _ in checks):
        caps = vg.capabilities(plan["argv"][0])["devices"]
        for model in ("pcie-root-port", "vfio-pci"):
            if model not in caps:
                checks.append(("error", f"This QEMU build has no {model} device."))
    users, complete = pci.device_users([function.vf])
    if users:
        checks.append(("error", f"VF {function.vf} is in use by {', '.join(users)}."))
    elif not complete:
        checks.append(("warn", "The VM supervisor will verify exclusive VF access before launch."))
    name = function.profiles[plan["vf_selection"]["profile"]]
    checks.append(("ok", f"{name} on VF {function.vf}, host GPU {function.pf}, IOMMU group {function.group}."))
    return checks


def current_path():
    return Path(vg.launcher.RUN_DIR) / "split-current.json"


def current_run():
    try:
        return json.loads(current_path().read_text())
    except (OSError, ValueError):
        return {}


def launch(cfg):
    if vg.service_active():
        raise RuntimeError("A VM is already running or stopping.")
    return vg.submit(cfg, prepare, "split", "split_gpu.py", current_path())


class Runtime(virtual_runtime.Runtime):
    """Use only the selected vendor-bound VF. Host PCI bindings are never changed."""

    def check_passthrough(self):
        function = selected(self.plan["vf_selection"])
        vm = VMConfig(self.plan["config"])
        devices = [d for d in vm.devices if str(d.get("driver", "")).startswith("vfio")]
        root = vm.device_by_id(self.plan["root_port"])
        if (self.plan.get("mode") != "split" or vm.profile != "windows" or self.plan.get("firmware_display")
                or self.plan["group"] != function.group or not root
                or root["driver"] != "pcie-root-port" or root.get("bus") != "pcie.0"
                or devices != [dict(driver="vfio-pci", host=function.vf, bus=root["id"])]
                or self.plan["argv"] != _argv(vm, function.vf)):
            raise RuntimeError("The Split GPU device or launch plan changed. Run preflight again.")
        return function

    def require_idle(self, vf):
        users, complete = pci.device_users([vf])
        if users or not complete:
            reason = ", ".join(users) or "device usage could not be verified"
            raise RuntimeError(f"Cannot use NVIDIA VF {vf}: {reason}.")

    def restore(self, field, original, applied):
        # The driver may already have cleared a type on QEMU exit. Never
        # overwrite an intervening assignment or write to replacement hardware.
        choice = self.plan["vf_selection"]
        card = discover().get(choice["pf"])
        fn = card and card[1].get(choice["vf"])
        if (not fn or fn.identity != choice["identity"] or fn.group != self.plan["group"]
                or pci.driver(fn.vf) != "nvidia" or pci.driver(fn.pf) != "nvidia"):
            raise RuntimeError("VF identity changed before cleanup. Check the VF on the host.")
        path = pci.PCI / fn.vf / field
        value = path.read_text().strip()
        if value == original:
            return
        if value != applied or fn.current not in (0, choice["profile"]):
            raise RuntimeError(f"VF {fn.vf} changed before cleanup. Check {field} on the host.")
        self.require_idle(fn.vf)
        path.write_text(original + "\n")

    def spawn_guest(self):
        fn = self.check_passthrough()
        self.require_idle(fn.vf)
        profile = str(self.plan["vf_selection"]["profile"])
        base = pci.PCI / fn.vf
        desired_values = {"power/control": "on", "nvidia/current_vgpu_type": profile}
        originals = {field: (base / field).read_text().strip() for field in desired_values}
        if originals["power/control"] not in ("auto", "on") or originals["nvidia/current_vgpu_type"] not in ("0", profile):
            raise RuntimeError(f"VF {fn.vf} changed before launch. Refresh its settings.")
        if originals != desired_values:
            # Preserve the exact starting state even if the supervisor is killed.
            record = dict(selection=self.plan["vf_selection"], group=fn.group, original=originals)
            with (self.directory / "vf-before.json").open("x") as output:
                os.fchmod(output.fileno(), 0o600)
                if os.geteuid() == 0:
                    os.fchown(output.fileno(), self.plan["uid"], self.plan["gid"])
                json.dump(record, output, indent=2)
                output.flush()
                os.fsync(output.fileno())
        for field, desired in desired_values.items():
            original = originals[field]
            path = base / field
            if path.read_text().strip() != original:
                raise RuntimeError(f"VF {fn.vf} changed before launch. Check {field} on the host.")
            if original != desired:
                path.write_text(desired + "\n")
                self.defer(self.restore, field, original, desired)
                if path.read_text().strip() != desired:
                    raise RuntimeError(f"The NVIDIA driver did not apply {field} on {fn.vf}.")
        return super().spawn_guest()


if __name__ == "__main__":
    sys.exit(virtual_runtime.main(Runtime))
