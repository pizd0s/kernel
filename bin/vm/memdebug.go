package main

import (
	"fmt"
	"os"
	"runtime"
	"slices"
	"strconv"
	"strings"
	"sync"
)

const (
	memDebugDepth      = 16
	memDebugTopSites   = 25
	memDebugTopObjects = 15
	memDebugTopChurn   = 15
)

var (
	memDebugPath   = os.Getenv("VM_MEM_DEBUG")
	memDebugFilter = os.Getenv("VM_MEM_DEBUG_FILTER")
	memDebugOn     = memDebugPath != ""
	memDebugMin    = parseMemDebugMin()
	memDebugTop    = parseMemDebugTop()
	memDebugOutMu  sync.Mutex
	memDebugFile   *os.File
)

func parseMemDebugMin() uint64 {
	if v := os.Getenv("VM_MEM_DEBUG_MIN"); v != "" {
		if kb, err := strconv.ParseUint(v, 10, 64); err == nil {
			return kb << 10
		}
	}

	if memDebugFilter != "" {
		return 0
	}

	return 256 << 10
}

func parseMemDebugTop() int {
	if v := os.Getenv("VM_MEM_DEBUG_TOP"); v != "" {
		if n, err := strconv.Atoi(v); err == nil && n > 0 {
			return n
		}
	}

	return memDebugTopSites
}

type MemKey [memDebugDepth]uintptr

type MemObj struct {
	site uint32
	size uint32
	of   uint32
}

type MemSite struct {
	pcs        []uintptr
	allocBytes uint64
	allocCount uint64
	curBytes   uint64
	curCount   uint64
	curMax     uint32
}

type MemSiteSnap struct {
	site  uint32
	bytes uint64
	count uint64
	max   uint32
}

type MemObjSnap struct {
	addr uint32
	size uint32
	of   uint32
	site uint32
}

type MemDebug struct {
	pid  int32
	cmd  string
	kind string // "gc" or "malloc"
	skip bool

	siteByKey map[MemKey]uint32
	sites     []MemSite
	objs      map[uint32]MemObj

	totalAllocBytes uint64
	totalAllocCount uint64
	curLiveBytes    uint64
	peakHeapPages   uint64
	peakBeforeGC    uint64
	youngGCs        uint64
	majorGCs        uint64

	peakLiveBytes    uint64
	peakTrackedBytes uint64
	peakLiveCount    uint64
	peakHistBytes    [6]uint64
	peakHistCount    [6]uint64
	peakSites        []MemSiteSnap
	peakObjects      []MemObjSnap
	lastSnapLive     uint64

	beforeTrackedBytes uint64
	beforeObjCount     uint64
	beforeSites        []MemSiteSnap
	beforeObjects      []MemObjSnap
}

func newMemDebug(p *Process, kind string) *MemDebug {
	cmd := ""

	if p.image != nil {
		cmd = strings.Join(p.image.argv.list(), " ")
	}

	skip := memDebugFilter != "" && !strings.Contains(cmd, memDebugFilter)

	return &MemDebug{
		pid:       p.pid,
		cmd:       cmd,
		kind:      kind,
		skip:      skip,
		siteByKey: map[MemKey]uint32{},
		objs:      map[uint32]MemObj{},
	}
}

func (d *MemDebug) site(skipFrames int) uint32 {
	var raw [memDebugDepth]uintptr

	n := runtime.Callers(skipFrames, raw[:])

	var key MemKey

	copy(key[:], raw[:n])

	if id, ok := d.siteByKey[key]; ok {
		return id
	}

	id := uint32(len(d.sites))
	pcs := make([]uintptr, n)
	copy(pcs, raw[:n])
	d.sites = append(d.sites, MemSite{pcs: pcs})
	d.siteByKey[key] = id

	return id
}

func (d *MemDebug) recordPages(pages uint64) {
	if pages > d.peakHeapPages {
		d.peakHeapPages = pages
	}
}

func (d *MemDebug) allocGC(addr, size, of uint32, pages uint64) {
	if d.skip {
		return
	}

	d.recordPages(pages)

	id := d.site(4)
	s := &d.sites[id]
	s.allocBytes += uint64(size)
	s.allocCount++
	d.totalAllocBytes += uint64(size)
	d.totalAllocCount++
	d.objs[addr] = MemObj{site: id, size: size, of: of}
}

func (d *MemDebug) afterYoung(oldYoung uint32, moved map[uint32]MemObj, liveBytes, beforeBytes uint32, pages uint64) {
	if d.skip {
		return
	}

	d.youngGCs++
	d.recordPages(pages)

	if uint64(beforeBytes) > d.peakBeforeGC {
		d.snapshotBeforeGC(uint64(beforeBytes))
	}

	for addr := range d.objs {
		if addr >= oldYoung {
			delete(d.objs, addr)
		}
	}

	for addr, obj := range moved {
		d.objs[addr] = obj
	}
}

func (d *MemDebug) afterAll(moved map[uint32]MemObj, liveBytes, beforeBytes uint32, pages uint64) {
	if d.skip {
		return
	}

	d.majorGCs++
	d.recordPages(pages)

	if uint64(beforeBytes) > d.peakBeforeGC {
		d.snapshotBeforeGC(uint64(beforeBytes))
	}

	d.objs = moved

	if uint64(liveBytes) > d.peakLiveBytes {
		d.snapshot(uint64(liveBytes))
	}
}

func (d *MemDebug) allocMalloc(addr, size uint32, pages uint64) {
	if d.skip {
		return
	}

	d.recordPages(pages)

	id := d.site(4)
	s := &d.sites[id]
	s.allocBytes += uint64(size)
	s.allocCount++
	s.curBytes += uint64(size)
	s.curCount++

	if size > s.curMax {
		s.curMax = size
	}

	d.totalAllocBytes += uint64(size)
	d.totalAllocCount++
	d.curLiveBytes += uint64(size)
	d.objs[addr] = MemObj{site: id, size: size}

	if d.curLiveBytes > d.peakLiveBytes {
		d.peakLiveBytes = d.curLiveBytes

		if d.curLiveBytes >= d.lastSnapLive+max(d.lastSnapLive/50, 64<<10) {
			d.snapshot(d.curLiveBytes)
			d.lastSnapLive = d.curLiveBytes
		}
	}
}

func (d *MemDebug) freeMalloc(addr uint32) {
	if d.skip {
		return
	}

	obj, ok := d.objs[addr]

	if !ok {
		return
	}

	delete(d.objs, addr)

	s := &d.sites[obj.site]
	s.curBytes -= uint64(obj.size)
	s.curCount--
	d.curLiveBytes -= uint64(obj.size)
}

func (d *MemDebug) resizeMalloc(addr, newSize uint32, pages uint64) {
	if d.skip {
		return
	}

	d.recordPages(pages)

	obj, ok := d.objs[addr]

	if !ok {
		return
	}

	old := uint64(obj.size)
	cur := uint64(newSize)
	s := &d.sites[obj.site]
	s.curBytes = s.curBytes - old + cur
	d.curLiveBytes = d.curLiveBytes - old + cur

	if cur > old {
		s.allocBytes += cur - old
		d.totalAllocBytes += cur - old
	}

	if newSize > s.curMax {
		s.curMax = newSize
	}

	obj.size = newSize
	d.objs[addr] = obj

	if d.curLiveBytes > d.peakLiveBytes {
		d.peakLiveBytes = d.curLiveBytes

		if d.curLiveBytes >= d.lastSnapLive+max(d.lastSnapLive/50, 64<<10) {
			d.snapshot(d.curLiveBytes)
			d.lastSnapLive = d.curLiveBytes
		}
	}
}

func sizeBucket(size uint32) int {
	switch {
	case size <= 64:
		return 0
	case size <= 1<<10:
		return 1
	case size <= 16<<10:
		return 2
	case size <= 256<<10:
		return 3
	case size <= 4<<20:
		return 4
	default:
		return 5
	}
}

func (d *MemDebug) gatherSnap() (uint64, [6]uint64, [6]uint64, []MemSiteSnap, []MemObjSnap) {
	perSite := make([]MemSiteSnap, len(d.sites))

	for i := range perSite {
		perSite[i].site = uint32(i)
	}

	var histB, histC [6]uint64
	var tracked uint64

	top := make([]MemObjSnap, 0, memDebugTopObjects+1)

	for addr, obj := range d.objs {
		tracked += uint64(obj.size)
		b := sizeBucket(obj.size)
		histB[b] += uint64(obj.size)
		histC[b]++

		ps := &perSite[obj.site]
		ps.bytes += uint64(obj.size)
		ps.count++

		if obj.size > ps.max {
			ps.max = obj.size
		}

		if len(top) < memDebugTopObjects || obj.size > top[len(top)-1].size {
			entry := MemObjSnap{addr: addr, size: obj.size, of: obj.of, site: obj.site}
			pos := len(top)

			for pos > 0 && top[pos-1].size < entry.size {
				pos--
			}

			if len(top) < memDebugTopObjects {
				top = append(top, MemObjSnap{})
			}

			copy(top[pos+1:], top[pos:])
			top[pos] = entry
		}
	}

	active := perSite[:0]

	for _, ps := range perSite {
		if ps.bytes > 0 {
			active = append(active, ps)
		}
	}

	slices.SortFunc(active, func(a, b MemSiteSnap) int {
		if a.bytes != b.bytes {
			if a.bytes > b.bytes {
				return -1
			}

			return 1
		}

		return 0
	})

	if len(active) > memDebugTop {
		active = active[:memDebugTop]
	}

	return tracked, histB, histC, slices.Clone(active), top
}

func (d *MemDebug) snapshot(liveBytes uint64) {
	tracked, histB, histC, active, top := d.gatherSnap()

	d.peakLiveBytes = liveBytes
	d.peakTrackedBytes = tracked
	d.peakLiveCount = uint64(len(d.objs))
	d.peakHistBytes = histB
	d.peakHistCount = histC
	d.peakSites = active
	d.peakObjects = top
}

func (d *MemDebug) snapshotBeforeGC(beforeBytes uint64) {
	tracked, _, _, active, top := d.gatherSnap()

	d.peakBeforeGC = beforeBytes
	d.beforeTrackedBytes = tracked
	d.beforeObjCount = uint64(len(d.objs))
	d.beforeSites = active
	d.beforeObjects = top
}

func fmtBytes(b uint64) string {
	switch {
	case b >= 1<<20:
		return fmt.Sprintf("%.2f MiB", float64(b)/(1<<20))
	case b >= 1<<10:
		return fmt.Sprintf("%.1f KiB", float64(b)/(1<<10))
	default:
		return fmt.Sprintf("%d B", b)
	}
}

func (d *MemDebug) formatStack(site uint32, indent string) string {
	lines := traceLines(d.sites[site].pcs)

	if len(lines) == 0 {
		return indent + "(no guest frames)\n"
	}

	var b strings.Builder

	for _, ln := range lines {
		b.WriteString(indent)
		b.WriteString(ln)
		b.WriteByte('\n')
	}

	return b.String()
}

func (d *MemDebug) report() {
	if d.skip {
		return
	}

	if d.peakSites == nil && len(d.objs) > 0 {
		var cur uint64

		for _, obj := range d.objs {
			cur += uint64(obj.size)
		}

		d.snapshot(max(cur, d.peakLiveBytes))
	}

	if d.peakLiveBytes < memDebugMin && d.peakHeapPages*pageSize < memDebugMin {
		return
	}

	var b strings.Builder

	fmt.Fprintf(&b, "\n=== memdebug pid=%d kind=%s cmd=%q ===\n", d.pid, d.kind, d.cmd)
	fmt.Fprintf(
		&b,
		"  peak_live=%s (tracked=%s, %d objs) | peak_heap=%s (%d pages) | peak_before_gc=%s | total_alloc=%s (%d objs) | gc=young:%d major:%d\n",
		fmtBytes(d.peakLiveBytes),
		fmtBytes(d.peakTrackedBytes),
		d.peakLiveCount,
		fmtBytes(d.peakHeapPages*pageSize),
		d.peakHeapPages,
		fmtBytes(d.peakBeforeGC),
		fmtBytes(d.totalAllocBytes),
		d.totalAllocCount,
		d.youngGCs,
		d.majorGCs,
	)

	labels := [6]string{"<=64B", "64B..1K", "1K..16K", "16K..256K", "256K..4M", ">4M"}
	b.WriteString("  SIZE HISTOGRAM AT PEAK:")

	for i, lbl := range labels {
		if d.peakHistCount[i] > 0 {
			fmt.Fprintf(&b, "  %s=%s(%d)", lbl, fmtBytes(d.peakHistBytes[i]), d.peakHistCount[i])
		}
	}

	b.WriteByte('\n')

	denom := max(d.peakTrackedBytes, 1)

	b.WriteString("  TOP LIVE AT PEAK (by allocation stack):\n")

	for i, ps := range d.peakSites {
		pct := 100.0 * float64(ps.bytes) / float64(denom)
		avg := ps.bytes / max(ps.count, 1)
		fmt.Fprintf(&b, "  #%02d %10s (%5.1f%%)  objs=%-7d avg=%-9s max=%s\n", i+1, fmtBytes(ps.bytes), pct, ps.count, fmtBytes(avg), fmtBytes(uint64(ps.max)))
		b.WriteString(d.formatStack(ps.site, "        "))
	}

	b.WriteString("  LARGEST LIVE OBJECTS AT PEAK:\n")

	for i, o := range d.peakObjects {
		fmt.Fprintf(&b, "  #%02d %10s  at=%#08x  of=%#x\n", i+1, fmtBytes(uint64(o.size)), o.addr, o.of)
		b.WriteString(d.formatStack(o.site, "        "))
	}

	if len(d.beforeSites) > 0 {
		bDenom := max(d.beforeTrackedBytes, 1)
		fmt.Fprintf(&b, "  TOP AT PEAK HEAP BEFORE GC (tracked=%s, %d objs):\n", fmtBytes(d.beforeTrackedBytes), d.beforeObjCount)

		for i, ps := range d.beforeSites {
			pct := 100.0 * float64(ps.bytes) / float64(bDenom)
			avg := ps.bytes / max(ps.count, 1)
			fmt.Fprintf(&b, "  #%02d %10s (%5.1f%%)  objs=%-7d avg=%-9s max=%s\n", i+1, fmtBytes(ps.bytes), pct, ps.count, fmtBytes(avg), fmtBytes(uint64(ps.max)))
			b.WriteString(d.formatStack(ps.site, "        "))
		}

		b.WriteString("  LARGEST OBJECTS AT PEAK HEAP BEFORE GC:\n")

		for i, o := range d.beforeObjects {
			fmt.Fprintf(&b, "  #%02d %10s  at=%#08x  of=%#x\n", i+1, fmtBytes(uint64(o.size)), o.addr, o.of)
			b.WriteString(d.formatStack(o.site, "        "))
		}
	}

	churn := make([]uint32, 0, len(d.sites))

	for i := range d.sites {
		if d.sites[i].allocBytes > 0 {
			churn = append(churn, uint32(i))
		}
	}

	slices.SortFunc(churn, func(a, b uint32) int {
		if d.sites[a].allocBytes != d.sites[b].allocBytes {
			if d.sites[a].allocBytes > d.sites[b].allocBytes {
				return -1
			}

			return 1
		}

		return 0
	})

	if len(churn) > memDebugTopChurn {
		churn = churn[:memDebugTopChurn]
	}

	churnDenom := max(d.totalAllocBytes, 1)

	b.WriteString("  TOP TOTAL ALLOCATIONS (churn):\n")

	for i, id := range churn {
		s := &d.sites[id]
		pct := 100.0 * float64(s.allocBytes) / float64(churnDenom)
		avg := s.allocBytes / max(s.allocCount, 1)
		fmt.Fprintf(&b, "  #%02d %10s (%5.1f%%)  objs=%-7d avg=%s\n", i+1, fmtBytes(s.allocBytes), pct, s.allocCount, fmtBytes(avg))
		b.WriteString(d.formatStack(id, "        "))
	}

	writeMemDebug(b.String())
}

func writeMemDebug(text string) {
	memDebugOutMu.Lock()

	defer memDebugOutMu.Unlock()

	if memDebugPath == "-" {
		_, _ = os.Stderr.WriteString(text)

		return
	}

	if memDebugFile == nil {
		f, err := os.OpenFile(memDebugPath, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o644)

		if err != nil {
			_, _ = os.Stderr.WriteString(text)

			return
		}

		memDebugFile = f
	}

	_, _ = memDebugFile.WriteString(text)
}

func (p *Process) memDebugMalloc(addr, size uint32) {
	if p.memDebug == nil {
		p.memDebug = newMemDebug(p, "malloc")
	}

	p.memDebug.allocMalloc(addr, size, p.inst.memory.pages)
}

func (p *Process) flushMemDebug() {
	if !memDebugOn {
		return
	}

	if p.kept != nil && p.kept.debug != nil {
		p.kept.debug.report()
		p.kept.debug = nil
	}

	if p.memDebug != nil {
		p.memDebug.report()
		p.memDebug = nil
	}
}
