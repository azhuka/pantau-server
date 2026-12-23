package sysinfo

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"runtime"
	"strconv"
	"strings"
	"time"

	"golang.org/x/sys/unix"
)

// HardwareSpecs matches `hardware_specs` in /api/report.
type HardwareSpecs struct {
	CPU      HWCPU      `json:"cpu"`
	Platform HWPlatform `json:"platform"`
	Memory   HWMemory   `json:"memory"`
	Disks    []HWDisk   `json:"disks"`
	Network  HWNetwork  `json:"network"`
	OS       HWOS       `json:"os"`
}

type HWCPU struct {
	Model string `json:"model"`
	Cores int    `json:"cores"`
	Arch  string `json:"arch"`
	MHz   string `json:"mhz"`
	Cache string `json:"cache"`
}

type HWPlatform struct {
	Virt          string `json:"virt"`
	Vendor        string `json:"vendor"`
	Product       string `json:"product"`
	BiosVersion   string `json:"bios_version"`
	BiosDate      string `json:"bios_date"`
	PlatformType  string `json:"platform_type"`
	PlatformLabel string `json:"platform_label"`
}

type HWMemory struct {
	RAMTotal  uint64 `json:"ram_total"`
	SwapTotal uint64 `json:"swap_total"`
}

type HWDisk struct {
	Name  string    `json:"name"`
	Size  string    `json:"size"`
	Type  string    `json:"type"`
	Model string    `json:"model"`
	Smart SmartInfo `json:"smart"`
}

type SmartInfo struct {
	IsVirtual          bool   `json:"is_virtual"`
	Health             string `json:"health"`
	StatusLabel        string `json:"status_label"`
	TempC              *int   `json:"temp_c"`
	WearoutPct         *int   `json:"wearout_pct"`
	WearoutRemaining   *int   `json:"wearout_remaining"`
	ReallocatedSectors *int   `json:"reallocated_sectors"`
	PowerOnHours       *int   `json:"power_on_hours"`
	DeviceType         string `json:"device_type"`
	Serial             string `json:"serial"`
	Firmware           string `json:"firmware"`
	Detail             string `json:"detail"`
}

type HWNetwork struct {
	Gateway    string       `json:"gateway"`
	DNS        []string     `json:"dns"`
	Interfaces []HWNetIface `json:"interfaces"`
}

type HWNetIface struct {
	Name  string `json:"name"`
	MAC   string `json:"mac"`
	Speed string `json:"speed"`
}

type HWOS struct {
	OSName   string `json:"os_name"`
	Kernel   string `json:"kernel"`
	Hostname string `json:"hostname"`
	BootTime string `json:"boot_time"`
}

// CollectHardwareSpecs gathers hardware/platform/SMART details with a 45s cache.
func CollectHardwareSpecs() HardwareSpecs {
	now := time.Now()
	stateMu.Lock()
	if hwCache != nil && now.Sub(hwCacheAt) < 45*time.Second {
		cached := *hwCache
		stateMu.Unlock()
		return cached
	}
	stateMu.Unlock()

	arch := Arch()
	if arch == "" {
		arch = runtime.GOARCH
	}
	mem := readMeminfo()
	specs := HardwareSpecs{
		CPU: HWCPU{
			Model: "Unknown CPU",
			Cores: runtime.NumCPU(),
			Arch:  arch,
		},
		Platform: HWPlatform{
			Virt: "Bare Metal / Physical",
		},
		Memory: HWMemory{
			RAMTotal:  mem["MemTotal"],
			SwapTotal: mem["SwapTotal"],
		},
		Disks: []HWDisk{},
		Network: HWNetwork{
			Gateway:    DefaultGateway(),
			DNS:        readDNS(),
			Interfaces: netInterfacesMeta(),
		},
		OS: HWOS{
			OSName:   OSPretty(),
			Kernel:   KernelRelease(),
			Hostname: GetHostname(),
		},
	}

	if raw, err := os.ReadFile("/proc/cpuinfo"); err == nil {
		for _, line := range strings.Split(string(raw), "\n") {
			k, v, ok := strings.Cut(line, ":")
			if !ok {
				continue
			}
			k = strings.TrimSpace(k)
			v = strings.TrimSpace(v)
			switch {
			case (k == "model name" || k == "Hardware" || k == "Processor") && specs.CPU.Model == "Unknown CPU":
				specs.CPU.Model = v
			case k == "cpu MHz" && specs.CPU.MHz == "":
				specs.CPU.MHz = v
			case k == "cache size" && specs.CPU.Cache == "":
				specs.CPU.Cache = v
			}
		}
	}

	readFirst := func(p string) string {
		b, err := os.ReadFile(p)
		if err != nil {
			return ""
		}
		return strings.TrimSpace(string(b))
	}
	specs.Platform.Vendor = readFirst("/sys/class/dmi/id/sys_vendor")
	specs.Platform.Product = readFirst("/sys/class/dmi/id/product_name")
	specs.Platform.BiosVersion = readFirst("/sys/class/dmi/id/bios_version")
	specs.Platform.BiosDate = readFirst("/sys/class/dmi/id/bios_date")

	if v := detectVirt(); v != "" {
		specs.Platform.Virt = v
	}
	classifyPlatform(&specs.Platform)

	virtUpper := strings.ToUpper(specs.Platform.Virt)
	isContainer := specs.Platform.PlatformType == "lxc" || virtUpper == "LXC" || virtUpper == "LXC-LIBVIRT" || virtUpper == "DOCKER" || virtUpper == "PODMAN"

	if isContainer {
		if d := rootfsDisk("Virtual (LXC)", "Container Allocation", "lxc"); d != nil {
			specs.Disks = append(specs.Disks, *d)
		}
	} else {
		ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
		out, err := exec.CommandContext(ctx, "lsblk", "-J", "-d", "-o", "NAME,SIZE,TYPE,ROTA,TRAN,MODEL").Output()
		cancel()
		if err == nil {
			var parsed struct {
				BlockDevices []struct {
					Name  string `json:"name"`
					Size  string `json:"size"`
					Type  string `json:"type"`
					Rota  any    `json:"rota"`
					Model string `json:"model"`
				} `json:"blockdevices"`
			}
			if json.Unmarshal(out, &parsed) == nil {
				for _, bd := range parsed.BlockDevices {
					if bd.Type != "disk" || bd.Name == "" {
						continue
					}
					dtype := "HDD"
					switch v := bd.Rota.(type) {
					case bool:
						if !v {
							dtype = "SSD"
						}
					case float64:
						if v == 0 {
							dtype = "SSD"
						}
					case string:
						if v == "0" || strings.EqualFold(v, "false") {
							dtype = "SSD"
						}
					}
					model := strings.TrimSpace(bd.Model)
					specs.Disks = append(specs.Disks, HWDisk{
						Name:  bd.Name,
						Size:  bd.Size,
						Type:  dtype,
						Model: model,
						Smart: CollectDiskSmartHealth(bd.Name, model, specs.Platform.PlatformType),
					})
				}
			}
		}
	}

	if len(specs.Disks) == 0 {
		t := "Disk"
		if isContainer {
			t = "Virtual (LXC)"
		}
		if d := rootfsDisk(t, "Root Partition", specs.Platform.PlatformType); d != nil {
			specs.Disks = append(specs.Disks, *d)
		}
	}

	if raw, err := os.ReadFile("/proc/uptime"); err == nil {
		parts := strings.Fields(string(raw))
		if len(parts) > 0 {
			if upSecs, err := strconv.ParseFloat(parts[0], 64); err == nil {
				bt := time.Now().Add(-time.Duration(upSecs * float64(time.Second)))
				specs.OS.BootTime = bt.Format("2006-01-02 15:04:05")
			}
		}
	}

	stateMu.Lock()
	hwCache = &specs
	hwCacheAt = now
	stateMu.Unlock()
	return specs
}

func rootfsDisk(dtype, model, platformType string) *HWDisk {
	var st unix.Statfs_t
	if err := unix.Statfs("/", &st); err != nil {
		return nil
	}
	totBytes := uint64(st.Frsize) * st.Blocks
	if totBytes == 0 {
		return nil
	}
	gb := float64(totBytes) / (1024 * 1024 * 1024)
	szStr := fmt.Sprintf("%.1fG", gb)
	if gb >= 1024 {
		szStr = fmt.Sprintf("%.1fT", gb/1024)
	}
	return &HWDisk{
		Name:  "rootfs",
		Size:  szStr,
		Type:  dtype,
		Model: model,
		Smart: CollectDiskSmartHealth("rootfs", model, platformType),
	}
}

func detectVirt() string {
	cmds := [][]string{{"systemd-detect-virt"}}
	if os.Geteuid() != 0 {
		cmds = append(cmds, []string{"/usr/bin/sudo", "-n", "systemd-detect-virt"})
	}
	for _, c := range cmds {
		ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
		out, err := exec.CommandContext(ctx, c[0], c[1:]...).Output()
		cancel()
		if err == nil {
			s := strings.TrimSpace(string(out))
			if s != "" && strings.ToLower(s) != "none" {
				return strings.ToUpper(s)
			}
		}
	}
	if b, err := os.ReadFile("/run/systemd/container"); err == nil {
		s := strings.TrimSpace(string(b))
		if s != "" && strings.ToLower(s) != "none" {
			return strings.ToUpper(s)
		}
	}
	for _, mp := range []string{"/proc/mounts", "/proc/self/mountinfo"} {
		if b, err := os.ReadFile(mp); err == nil {
			s := string(b)
			if strings.Contains(s, "lxcfs") || strings.Contains(s, "fuse.lxcfs") {
				return "LXC"
			}
		}
	}
	for _, cg := range []string{"/proc/1/cgroup", "/proc/self/cgroup"} {
		if b, err := os.ReadFile(cg); err == nil {
			s := string(b)
			for _, k := range []string{"/lxc/", "/lxc.payload", "/lxc.monitor", "machine-lxc", "lxc/"} {
				if strings.Contains(s, k) {
					return "LXC"
				}
			}
			if strings.Contains(s, "/docker/") || strings.Contains(s, "/docker.service") {
				return "DOCKER"
			}
			if strings.Contains(s, "/containerd/") {
				return "CONTAINER"
			}
		}
	}
	if _, err := os.Stat("/.dockerenv"); err == nil {
		return "DOCKER"
	}
	return ""
}

func classifyPlatform(p *HWPlatform) {
	v := strings.ToUpper(p.Virt)
	switch v {
	case "LXC", "LXC-LIBVIRT", "DOCKER", "PODMAN", "CONTAINER", "WSL", "SYSTEMD-NSPAWN":
		p.PlatformType = "lxc"
		if v == "LXC" || v == "LXC-LIBVIRT" {
			p.PlatformLabel = "LXC Container"
		} else {
			p.PlatformLabel = fmt.Sprintf("Container (%s)", v)
		}
	case "KVM", "QEMU", "VMWARE", "XEN", "VIRTUALBOX", "ORACLE", "HYPERV", "BOCHS", "BHYVE":
		p.PlatformType = "vm"
		p.PlatformLabel = fmt.Sprintf("VM (%s)", v)
	case "", "BARE METAL / PHYSICAL", "NONE", "UNKNOWN":
		p.Virt = "Bare Metal / Physical"
		p.PlatformType = "baremetal"
		p.PlatformLabel = "Baremetal"
	default:
		p.PlatformType = "vm"
		p.PlatformLabel = fmt.Sprintf("VM (%s)", v)
	}
}

// CollectDiskSmartHealth gathers S.M.A.R.T. / NVMe health for a disk.
func CollectDiskSmartHealth(diskName, diskModel, platformType string) SmartInfo {
	res := SmartInfo{
		Health:      "unknown",
		StatusLabel: "UNAVAILABLE",
		DeviceType:  "disk",
		Detail:      "SMART tool unavailable",
	}

	nameClean := strings.ToLower(strings.TrimSpace(diskName))
	modelClean := strings.ToUpper(diskModel)
	isVirt := nameClean == "rootfs" || platformType == "lxc" || platformType == "docker" || platformType == "podman" || platformType == "container"
	if !isVirt {
		for _, vk := range []string{"QEMU", "VBOX", "VMWARE", "VIRTIO", "XEN", "KVM", "BOCHS", "BHYVE", "CONTAINER", "VIRTUAL"} {
			if strings.Contains(modelClean, vk) {
				isVirt = true
				break
			}
		}
	}
	if !isVirt && platformType == "vm" && (modelClean == "HARDDISK" || modelClean == "DISK" || modelClean == "VIRTUAL DISK" || modelClean == "") {
		isVirt = true
	}
	if !isVirt {
		if target, err := os.Readlink("/sys/block/" + diskName); err == nil {
			if strings.Contains(target, "virtio") || strings.Contains(target, "/virtual/") {
				isVirt = true
			}
		}
	}
	if isVirt {
		res.IsVirtual = true
		res.StatusLabel = "Virtual (Host)"
		res.DeviceType = "virtual"
		res.Detail = "Virtual (Host Managed)"
		return res
	}

	devPath := diskName
	if !strings.HasPrefix(devPath, "/dev/") {
		devPath = "/dev/" + diskName
	}

	if strings.Contains(diskName, "nvme") {
		if nvmeBin, err := exec.LookPath("nvme"); err == nil {
			if out, ok := runPrivilegedJSON(nvmeBin, "smart-log", devPath, "-o", "json"); ok {
				var raw map[string]any
				if json.Unmarshal([]byte(out), &raw) == nil {
					res.DeviceType = "nvme"
					if tk, ok := asInt(raw["temperature"]); ok && tk > 200 {
						t := tk - 273
						res.TempC = &t
					}
					if poh, ok := asInt(raw["power_on_hours"]); ok {
						res.PowerOnHours = &poh
					}
					if pu, ok := asInt(raw["percent_used"]); ok {
						res.WearoutPct = &pu
						rem := 100 - pu
						if rem < 0 {
							rem = 0
						}
						res.WearoutRemaining = &rem
					}
					res.Health = "healthy"
					res.StatusLabel = "PASSED"
					res.Detail = "Normal (NVMe)"
					if cw, ok := asInt(raw["critical_warning"]); ok && cw != 0 {
						res.Health = "critical"
						res.StatusLabel = "FAILED"
						res.Detail = fmt.Sprintf("NVMe Critical Warning (0x%x)", cw)
					} else if pu, ok := asInt(raw["percent_used"]); ok && pu >= 100 {
						res.Health = "warning"
						res.StatusLabel = "WARNING"
						res.Detail = fmt.Sprintf("NVMe Wearout %d%%", pu)
					} else if me, ok := asInt(raw["media_errors"]); ok && me > 0 {
						res.Health = "warning"
						res.StatusLabel = "WARNING"
						res.Detail = fmt.Sprintf("NVMe Media Errors: %d", me)
					} else if sp, okSp := asInt(raw["available_spare"]); okSp {
						if th, okTh := asInt(raw["available_spare_threshold"]); okTh && sp < th {
							res.Health = "critical"
							res.StatusLabel = "FAILED"
							res.Detail = fmt.Sprintf("NVMe Available Spare Low (%d%% < %d%%)", sp, th)
						}
					}
					return res
				}
			}
		}
	}

	if smartBin, err := exec.LookPath("smartctl"); err == nil {
		if out, ok := runPrivilegedJSON(smartBin, "-j", "-H", "-A", "-i", devPath); ok {
			var raw map[string]any
			if json.Unmarshal([]byte(out), &raw) == nil {
				if ser, ok := raw["serial_number"].(string); ok {
					res.Serial = ser
				}
				if fw, ok := raw["firmware_version"].(string); ok {
					res.Firmware = fw
				}
				if tempObj, ok := raw["temperature"].(map[string]any); ok {
					if cur, ok := asInt(tempObj["current"]); ok {
						res.TempC = &cur
					}
				}
				if pohObj, ok := raw["power_on_time"].(map[string]any); ok {
					if hrs, ok := asInt(pohObj["hours"]); ok {
						res.PowerOnHours = &hrs
					}
				}
				if nvmeLog, ok := raw["nvme_smart_health_information_log"].(map[string]any); ok {
					res.DeviceType = "nvme"
					if pu, ok := asInt(nvmeLog["percentage_used"]); ok {
						res.WearoutPct = &pu
						rem := 100 - pu
						if rem < 0 {
							rem = 0
						}
						res.WearoutRemaining = &rem
					}
					if cw, ok := asInt(nvmeLog["critical_warning"]); ok && cw != 0 {
						res.Health = "critical"
						res.StatusLabel = "FAILED"
						res.Detail = fmt.Sprintf("NVMe Critical Warning (0x%x)", cw)
					}
				}
				if ataObj, ok := raw["ata_smart_attributes"].(map[string]any); ok {
					if tbl, ok := ataObj["table"].([]any); ok {
						for _, entry := range tbl {
							attr, ok := entry.(map[string]any)
							if !ok {
								continue
							}
							aid, _ := asInt(attr["id"])
							if aid == 5 {
								if rawObj, ok := attr["raw"].(map[string]any); ok {
									if rv, ok := asInt(rawObj["value"]); ok {
										res.ReallocatedSectors = &rv
									}
								}
							} else if aid == 177 || aid == 231 || aid == 233 {
								if val, ok := asInt(attr["value"]); ok && val >= 0 && val <= 100 {
									res.WearoutRemaining = &val
									used := 100 - val
									res.WearoutPct = &used
								}
							}
						}
					}
				}
				if ss, ok := raw["smart_status"].(map[string]any); ok {
					if passed, ok := ss["passed"].(bool); ok {
						if passed {
							res.Health = "healthy"
							res.StatusLabel = "PASSED"
							res.Detail = "Normal"
						} else {
							res.Health = "critical"
							res.StatusLabel = "FAILED"
							res.Detail = "S.M.A.R.T. Health Check FAILED"
						}
					}
				}
				return res
			}
		}
	}

	return res
}

func runPrivilegedJSON(bin string, args ...string) (string, bool) {
	prefixes := [][]string{{bin}}
	if os.Geteuid() != 0 {
		prefixes = [][]string{{"sudo", "-n", bin}, {bin}}
	}
	for _, p := range prefixes {
		ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
		cmdArgs := append(append([]string{}, p[1:]...), args...)
		out, _ := exec.CommandContext(ctx, p[0], cmdArgs...).Output()
		cancel()
		s := strings.TrimSpace(string(out))
		if strings.HasPrefix(s, "{") {
			return s, true
		}
	}
	return "", false
}

func asInt(v any) (int, bool) {
	switch n := v.(type) {
	case float64:
		return int(n), true
	case int:
		return n, true
	}
	return 0, false
}
