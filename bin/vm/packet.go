package main

const (
	packetData = iota
	packetEnd
)

type Packet struct {
	kind  uint8
	data  []byte
	files []*Description

	arg uint32

	// view is a description of data, a write's source of a gathered
	// vector: the packet's own while no other holds it (bytes).
	view *Description
}

// bytes is a description of the packet's data, for what reads a write's
// bytes as a file's: the one it made before while no other holds it.
func (pk *Packet) bytes() *Description {
	if d := pk.view; d != nil && d.holders.Load() == 1 {
		f := d.memory()

		f.mem.data, f.at, f.n, d.offset = pk.data, 0, int64(len(pk.data)), 0

		return d
	}

	pk.view = bytesFile(pk.data)

	return pk.view
}
