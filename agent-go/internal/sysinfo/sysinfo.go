package sysinfo

import (
	"context"
	"encoding/binary"
	"fmt"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	"golang.org/x/sys/unix"
)

var (
	diskTypes = map[string]bool{
		"ext4": true, "ext3": true, "ext2": true, "xfs": true,
		"btrfs": true, "zfs": true, "vfat": true, "ntfs": true,
		"f2fs": true, "overlay": true,
	}

	stateMu   sync.Mutex
	hasPrevCPU bool
	prevIdle  uint64
	prevTotal uint64

	netPrev  = map[string][2]uint64{}
	netPrevT time.Time

	diskPrev  = map[string]diskIOCounter{}
	diskPrevT time.Time

	hwCacheAt time.Time
	hwCache   *HardwareSpecs
)

type diskIOCounter struct {
	reads, secRead, writes, secWrite, ioMS uint64
}

// SystemTelemetry matches `system` in /api/report.
type SystemTelemetry struct {
	CPU       float64     `json:"cpu"`
	Load1     float64     `json:"load1"`
	Load5     float64     `json:"load5"`
	Load15    float64     `json:"load15"`
	MemTotal  uint64      `json:"mem_total"`
	MemUsed   uint64      `json:"mem_used"`
	MemAvail  uint64      `json:"mem_avail"`
	SwapTotal uint64      `json:"swap_total"`
	SwapUsed  uint64      `json:"swap_used"`
	Procs     int         `json:"procs"`
	Uptime    *int        `json:"uptime"`
	Disks     []DiskUsage `json:"disks"`
	Net       []NetIface  `json:"net"`
	TopProcs  TopProcs    `json:"top_procs"`
}

// DiskUsage matches an item in `system.disks`.
type DiskUsage struct {
	Mount     string   `json:"mount"`
	Type      string   `json:"type"`
	Total     uint64   `json:"total"`
	Used      uint64   `json:"used"`
	Pct       float64  `json:"pct"`
	IsRO      bool     `json:"is_ro"`
	ReadKBS   *float64 `json:"read_kb_s,omitempty"`
	WriteKBS  *float64 `json:"write_kb_s,omitempty"`
	ReadIOPS  *float64 `json:"read_iops,omitempty"`
	WriteIOPS *float64 `json:"write_iops,omitempty"`
	IOUtil    *float64 `json:"io_util,omitempty"`
}

// NetIface matches an item in `system.net`.
type NetIface struct {
	Iface   string   `json:"iface"`
	RX      uint64   `json:"rx"`
	TX      uint64   `json:"tx"`
	RXRate  int64    `json:"rx_rate"`
	TXRate  int64    `json:"tx_rate"`
	IsUp    int      `json:"is_up"`
	IPAddrs []string `json:"ip_addrs"`
	MAC     string   `json:"mac"`
	Speed   string   `json:"speed"`
}

// ProcEntry matches an item in `system.top_procs.cpu` or `mem`.
type ProcEntry struct {
	PID   int     `json:"pid"`
	User  string  `json:"user"`
	Comm  string  `json:"comm"`
	State string  `json:"state"`
	CPU   float64 `json:"cpu"`
	Mem   float64 `json:"mem"`
}

// TopProcs matches `system.top_procs`.
type TopProcs struct {
	CPU []ProcEntry `json:"cpu"`
	Mem []ProcEntry `json:"mem"`
}

// GetHostname returns the OS hostname.
func GetHostname() string {
	h, err := os.Hostname()
	if err != nil {
		return ""
	}
	return h
}

// GetLocalIP returns the outbound local IPv4 address (or 127.0.0.1 fallback).
func GetLocalIP() string {
	conn, err := net.DialTimeout("udp4", "8.8.8.8:80", 2*time.Second)
	if err != nil {
		return "127.0.0.1"
	}
	defer conn.Close()
	if addr, ok := conn.LocalAddr().(*net.UDPAddr); ok && addr.IP != nil {
		return addr.IP.String()
	}
	return "127.0.0.1"
}

// KernelRelease returns `uname -r`.
func KernelRelease() string {
	var u unix.Utsname
	if err := unix.Uname(&u); err != nil {
		return ""
	}
	return unix.ByteSliceToString(u.Release[:])
}

// Arch returns machine architecture matching Python's `platform.machine()` (e.g. x86_64, aarch64).
func Arch() string {
	var u unix.Utsname
	if err := unix.Uname(&u); err == nil {
		if m := unix.ByteSliceToString(u.Machine[:]); m != "" {
			return m
		}
	}
	return runtime.GOARCH
}

// OSPretty returns PRETTY_NAME from /etc/os-release.
func OSPretty() string {
	raw, err := os.ReadFile("/etc/os-release")
	if err != nil {
		return ""
	}
	fields := map[string]string{}
	for _, line := range strings.Split(string(raw), "\n") {
		line = strings.TrimSpace(line)
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		if k, v, ok := strings.Cut(line, "="); ok {
			fields[k] = strings.Trim(strings.TrimSpace(v), `"`)
		}
	}
	if p := fields["PRETTY_NAME"]; p != "" {
		return p
	}
	ver := fields["VERSION_ID"]
	if ver == "" {
		ver = fields["VERSION"]
	}
	return strings.TrimSpace(fields["NAME"] + " " + ver)
}

func readMeminfo() map[string]uint64 {
	mem := map[string]uint64{}
	raw, err := os.ReadFile("/proc/meminfo")
	if err != nil {
		return mem
	}
	for _, line := range strings.Split(string(raw), "\n") {
		k, v, ok := strings.Cut(line, ":")
		if !ok {
			continue
		}
		fields := strings.Fields(v)
		if len(fields) == 0 {
			continue
		}
		if n, err := strconv.ParseUint(fields[0], 10, 64); err == nil {
			mem[strings.TrimSpace(k)] = n * 1024
		}
	}
	return mem
}

func cpuPercent() float64 {
	raw, err := os.ReadFile("/proc/stat")
	if err != nil {
		return 0
	}
	firstLine, _, _ := strings.Cut(string(raw), "\n")
	fields := strings.Fields(firstLine)
	if len(fields) < 5 || !strings.HasPrefix(fields[0], "cpu") {
		return 0
	}
	var total, idle uint64
	for i, s := range fields[1:] {
		v, _ := strconv.ParseUint(s, 10, 64)
		total += v
		if i == 3 || i == 4 {
			idle += v
		}
	}

	stateMu.Lock()
	defer stateMu.Unlock()
	if !hasPrevCPU {
		hasPrevCPU = true
		prevIdle = idle
		prevTotal = total
		return 0
	}
	idleD := float64(idle - prevIdle)
	totalD := float64(total - prevTotal)
	prevIdle = idle
	prevTotal = total
	if totalD <= 0 {
		return 0
	}
	pct := (1.0 - idleD/totalD) * 100.0
	if pct < 0 {
		return 0
	}
	if pct > 100 {
		return 100
	}
	return pct
}

// CollectSystem gathers CPU, load, memory, swap, procs, uptime, disks, net, and top_procs.
func CollectSystem() SystemTelemetry {
	mem := readMeminfo()
	memTotal := mem["MemTotal"]
	memAvail, ok := mem["MemAvailable"]
	if !ok {
		memAvail = memTotal
	}
	memUsed := uint64(0)
	if memTotal >= memAvail {
		memUsed = memTotal - memAvail
	}
	swapTotal := mem["SwapTotal"]
	swapFree, ok := mem["SwapFree"]
	if !ok {
		swapFree = swapTotal
	}
	swapUsed := uint64(0)
	if swapTotal >= swapFree {
		swapUsed = swapTotal - swapFree
	}

	var loads [3]float64
	if raw, err := os.ReadFile("/proc/loadavg"); err == nil {
		parts := strings.Fields(string(raw))
		for i := 0; i < 3 && i < len(parts); i++ {
			loads[i], _ = strconv.ParseFloat(parts[i], 64)
		}
	}

	var uptime *int
	if raw, err := os.ReadFile("/proc/uptime"); err == nil {
		parts := strings.Fields(string(raw))
		if len(parts) > 0 {
			if f, err := strconv.ParseFloat(parts[0], 64); err == nil {
				u := int(f)
				uptime = &u
			}
		}
	}

	procs := 0
	if entries, err := os.ReadDir("/proc"); err == nil {
		for _, e := range entries {
			if isDigits(e.Name()) {
				procs++
			}
		}
	}

	return SystemTelemetry{
		CPU:       cpuPercent(),
		Load1:     loads[0],
		Load5:     loads[1],
		Load15:    loads[2],
		MemTotal:  memTotal,
		MemUsed:   memUsed,
		MemAvail:  memAvail,
		SwapTotal: swapTotal,
		SwapUsed:  swapUsed,
		Procs:     procs,
		Uptime:    uptime,
		Disks:     CollectDisks(),
		Net:       CollectNet(),
		TopProcs:  CollectTopProcesses(100),
	}
}

func isDigits(s string) bool {
	if s == "" {
		return false
	}
	for i := 0; i < len(s); i++ {
		if s[i] < '0' || s[i] > '9' {
			return false
		}
	}
	return true
}

func round1(v float64) float64 {
	return float64(int(v*10+0.5)) / 10.0
}

// CollectDisks reads /proc/diskstats and /proc/mounts.
func CollectDisks() []DiskUsage {
	out := []DiskUsage{}
	now := time.Now()

	stateMu.Lock()
	var dt float64
	if !diskPrevT.IsZero() {
		dt = now.Sub(diskPrevT).Seconds()
	}
	prevMap := diskPrev
	stateMu.Unlock()

	ioRates := map[string][5]float64{}
	currIO := map[string]diskIOCounter{}
	if raw, err := os.ReadFile("/proc/diskstats"); err == nil {
		for _, line := range strings.Split(string(raw), "\n") {
			parts := strings.Fields(line)
			if len(parts) < 14 {
				continue
			}
			dev := parts[2]
			if strings.HasPrefix(dev, "loop") || strings.HasPrefix(dev, "ram") || strings.HasPrefix(dev, "sr") {
				continue
			}
			reads, _ := strconv.ParseUint(parts[3], 10, 64)
			secRead, _ := strconv.ParseUint(parts[5], 10, 64)
			writes, _ := strconv.ParseUint(parts[7], 10, 64)
			secWrite, _ := strconv.ParseUint(parts[9], 10, 64)
			ioMS, _ := strconv.ParseUint(parts[12], 10, 64)

			currIO[dev] = diskIOCounter{reads: reads, secRead: secRead, writes: writes, secWrite: secWrite, ioMS: ioMS}
			var rKB, wKB, rIOPS, wIOPS, utilPct float64
			if prev, ok := prevMap[dev]; ok && dt > 0 {
				if secRead >= prev.secRead {
					rKB = float64(secRead-prev.secRead) * 512.0 / 1024.0 / dt
				}
				if secWrite >= prev.secWrite {
					wKB = float64(secWrite-prev.secWrite) * 512.0 / 1024.0 / dt
				}
				if reads >= prev.reads {
					rIOPS = float64(reads-prev.reads) / dt
				}
				if writes >= prev.writes {
					wIOPS = float64(writes-prev.writes) / dt
				}
				if ioMS >= prev.ioMS {
					utilPct = float64(ioMS-prev.ioMS) / (dt * 1000.0) * 100.0
					if utilPct > 100 {
						utilPct = 100
					}
				}
			}
			ioRates[dev] = [5]float64{round1(rKB), round1(wKB), round1(rIOPS), round1(wIOPS), round1(utilPct)}
		}
	}

	stateMu.Lock()
	diskPrev = currIO
	diskPrevT = now
	stateMu.Unlock()

	rawMounts, err := os.ReadFile("/proc/mounts")
	if err != nil {
		return out
	}
	lines := strings.Split(strings.TrimSpace(string(rawMounts)), "\n")
	mountDevMap := map[string]string{}
	for _, line := range lines {
		parts := strings.Fields(line)
		if len(parts) >= 3 && diskTypes[parts[2]] && strings.HasPrefix(parts[0], "/dev/") {
			if real, err := filepath.EvalSymlinks(parts[0]); err == nil {
				mountDevMap[parts[1]] = filepath.Base(real)
			}
		}
	}

	for _, line := range lines {
		parts := strings.Fields(line)
		if len(parts) < 3 {
			continue
		}
		mount, fstype := parts[1], parts[2]
		if !diskTypes[fstype] || len(out) >= 20 {
			continue
		}
		var opts []string
		if len(parts) >= 4 {
			opts = strings.Split(parts[3], ",")
		}
		var st unix.Statfs_t
		if err := unix.Statfs(mount, &st); err != nil {
			continue
		}
		isRO := (st.Flags & unix.ST_RDONLY) != 0
		for _, o := range opts {
			if o == "ro" {
				isRO = true
				break
			}
		}
		total := uint64(st.Frsize) * st.Blocks
		avail := uint64(st.Frsize) * st.Bavail
		used := uint64(0)
		if total >= avail {
			used = total - avail
		}
		pct := 0.0
		if total > 0 {
			pct = round1(float64(used) * 100.0 / float64(total))
		}

		item := DiskUsage{
			Mount: mount,
			Type:  fstype,
			Total: total,
			Used:  used,
			Pct:   pct,
			IsRO:  isRO,
		}
		if devName, ok := mountDevMap[mount]; ok {
			rates, found := ioRates[devName]
			if !found {
				for k, v := range ioRates {
					if strings.HasPrefix(devName, k) || strings.HasPrefix(k, devName) {
						rates = v
						found = true
						break
					}
				}
			}
			if found {
				rkb, wkb, ri, wi, util := rates[0], rates[1], rates[2], rates[3], rates[4]
				item.ReadKBS = &rkb
				item.WriteKBS = &wkb
				item.ReadIOPS = &ri
				item.WriteIOPS = &wi
				item.IOUtil = &util
			}
		}
		out = append(out, item)
	}
	return out
}

// CollectNet reads /proc/net/dev, /proc/net/fib_trie, and /sys/class/net.
func CollectNet() []NetIface {
	raw, err := os.ReadFile("/proc/net/dev")
	if err != nil {
		return []NetIface{}
	}
	lines := strings.Split(strings.TrimSpace(string(raw)), "\n")
	if len(lines) <= 2 {
		return []NetIface{}
	}

	ipMap := collectFibTrieIPs()
	now := time.Now()

	stateMu.Lock()
	var dt float64
	if !netPrevT.IsZero() {
		dt = now.Sub(netPrevT).Seconds()
	}
	prevNet := netPrev
	stateMu.Unlock()

	ifaces := make([]NetIface, 0, 16)
	newPrev := map[string][2]uint64{}

	for _, line := range lines[2:] {
		cleaned := strings.Replace(line, ":", " ", 1)
		parts := strings.Fields(cleaned)
		if len(parts) < 10 {
			continue
		}
		name := parts[0]
		rx, _ := strconv.ParseUint(parts[1], 10, 64)
		tx, _ := strconv.ParseUint(parts[9], 10, 64)
		newPrev[name] = [2]uint64{rx, tx}

		if strings.HasPrefix(name, "lo") {
			continue
		}
		var rxRate, txRate int64
		if prev, ok := prevNet[name]; ok && dt > 0 {
			if rx >= prev[0] {
				rxRate = int64(float64(rx-prev[0]) / dt)
			}
			if tx >= prev[1] {
				txRate = int64(float64(tx-prev[1]) / dt)
			}
		}

		isUp := 0
		if b, err := os.ReadFile(fmt.Sprintf("/sys/class/net/%s/operstate", name)); err == nil {
			if strings.TrimSpace(string(b)) == "up" {
				isUp = 1
			}
		}
		mac := ""
		if b, err := os.ReadFile(fmt.Sprintf("/sys/class/net/%s/address", name)); err == nil {
			mac = strings.TrimSpace(string(b))
		}
		speed := "Auto / Virtual"
		if b, err := os.ReadFile(fmt.Sprintf("/sys/class/net/%s/speed", name)); err == nil {
			sp := strings.TrimSpace(string(b))
			if v, err := strconv.Atoi(sp); err == nil && v > 0 {
				speed = fmt.Sprintf("%d Mbps", v)
			}
		}
		ips := ipMap[name]
		if ips == nil {
			ips = []string{}
		} else if len(ips) > 4 {
			ips = ips[:4]
		}

		ifaces = append(ifaces, NetIface{
			Iface:   name,
			RX:      rx,
			TX:      tx,
			RXRate:  rxRate,
			TXRate:  txRate,
			IsUp:    isUp,
			IPAddrs: ips,
			MAC:     mac,
			Speed:   speed,
		})
		if len(ifaces) >= 16 {
			break
		}
	}

	stateMu.Lock()
	netPrev = newPrev
	netPrevT = now
	stateMu.Unlock()

	return ifaces
}

func collectFibTrieIPs() map[string][]string {
	ipMap := map[string][]string{}
	raw, err := os.ReadFile("/proc/net/fib_trie")
	if err != nil {
		return ipMap
	}
	curIface := ""
	for _, ln := range strings.Split(string(raw), "\n") {
		ln = strings.TrimSpace(ln)
		if strings.HasPrefix(ln, "Ifa:") {
			parts := strings.Fields(ln)
			if len(parts) > 1 {
				curIface = parts[len(parts)-1]
			}
		} else if curIface != "" && strings.HasPrefix(ln, "LOCAL") {
			parts := strings.Fields(ln)
			if len(parts) == 0 {
				continue
			}
			ipStr := parts[len(parts)-1]
			ip := net.ParseIP(ipStr)
			if ip == nil || ip.IsLoopback() || ip.IsLinkLocalUnicast() || ip.IsMulticast() || ip.IsUnspecified() {
				continue
			}
			exists := false
			for _, existing := range ipMap[curIface] {
				if existing == ipStr {
					exists = true
					break
				}
			}
			if !exists {
				ipMap[curIface] = append(ipMap[curIface], ipStr)
			}
		}
	}
	return ipMap
}

// CollectTopProcesses returns top N processes by CPU and Memory.
func CollectTopProcesses(limit int) TopProcs {
	if limit <= 0 {
		limit = 100
	}
	return TopProcs{
		CPU: runPS("--sort=-%cpu", limit),
		Mem: runPS("--sort=-%mem", limit),
	}
}

func runPS(sortFlag string, limit int) []ProcEntry {
	out := []ProcEntry{}
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	raw, err := exec.CommandContext(ctx, "ps", "-eo", "pid,user,comm,state,%cpu,%mem", sortFlag).Output()
	if err != nil {
		return out
	}
	lines := strings.Split(strings.TrimSpace(string(raw)), "\n")
	if len(lines) <= 1 {
		return out
	}
	for _, line := range lines[1:] {
		if len(out) >= limit {
			break
		}
		fields := strings.Fields(line)
		if len(fields) < 6 {
			continue
		}
		pid, err := strconv.Atoi(fields[0])
		if err != nil {
			continue
		}
		cpuVal, _ := strconv.ParseFloat(fields[4], 64)
		memVal, _ := strconv.ParseFloat(fields[5], 64)
		out = append(out, ProcEntry{
			PID:   pid,
			User:  fields[1],
			Comm:  fields[2],
			State: fields[3],
			CPU:   cpuVal,
			Mem:   memVal,
		})
	}
	return out
}

// DefaultGateway reads /proc/net/route for default route 00000000.
func DefaultGateway() string {
	raw, err := os.ReadFile("/proc/net/route")
	if err != nil {
		return ""
	}
	for _, line := range strings.Split(string(raw), "\n") {
		fields := strings.Fields(line)
		if len(fields) >= 3 && fields[1] == "00000000" {
			val, err := strconv.ParseUint(fields[2], 16, 32)
			if err != nil {
				continue
			}
			var b [4]byte
			binary.LittleEndian.PutUint32(b[:], uint32(val))
			return net.IPv4(b[0], b[1], b[2], b[3]).String()
		}
	}
	return ""
}

func readDNS() []string {
	dns := []string{}
	raw, err := os.ReadFile("/etc/resolv.conf")
	if err != nil {
		return dns
	}
	seen := map[string]bool{}
	for _, line := range strings.Split(string(raw), "\n") {
		if strings.HasPrefix(line, "nameserver") {
			parts := strings.Fields(line)
			if len(parts) > 1 && !seen[parts[1]] {
				seen[parts[1]] = true
				dns = append(dns, parts[1])
			}
		}
	}
	return dns
}

func netInterfacesMeta() []HWNetIface {
	out := []HWNetIface{}
	entries, err := os.ReadDir("/sys/class/net")
	if err != nil {
		return out
	}
	names := make([]string, 0, len(entries))
	for _, e := range entries {
		n := e.Name()
		if n == "lo" || n == "bonding_masters" {
			continue
		}
		names = append(names, n)
	}
	sort.Strings(names)
	for _, name := range names {
		mac := ""
		if b, err := os.ReadFile(filepath.Join("/sys/class/net", name, "address")); err == nil {
			mac = strings.TrimSpace(string(b))
		}
		speed := "Auto / Virtual"
		if b, err := os.ReadFile(filepath.Join("/sys/class/net", name, "speed")); err == nil {
			if sp, err := strconv.Atoi(strings.TrimSpace(string(b))); err == nil && sp > 0 {
				speed = fmt.Sprintf("%d Mbps", sp)
			}
		}
		out = append(out, HWNetIface{Name: name, MAC: mac, Speed: speed})
	}
	return out
}
