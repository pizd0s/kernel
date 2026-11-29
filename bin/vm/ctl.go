package main

// The bytes and the descriptors a Ctl has room for in itself, of its
// request and of its answer each.
const (
	ctlRoom  = 96
	ctlSlots = 2
)

type Ctl struct {
	data   []byte
	files  []*Description
	opened uint32
	answer []byte
	got    []*Description

	// The request's bytes and descriptors, and then the answer's, are
	// here when they fit, the Ctl's own: nothing keeps them past the
	// call.
	room  [ctlRoom]byte
	back  [ctlRoom]byte
	slots [ctlSlots]*Description
	took  [ctlSlots]*Description
}

func (r *Ctl) op() uint32 {
	return rCtl
}

func (r *Ctl) unserved() error {
	return ENOTTY
}

func (r *Ctl) ser(p *Process, b []byte) (uint32, []byte, []*Description) {
	return 0, append(b, r.data...), r.files
}

func (r *Ctl) des(p *Process, pk *Packet) error {
	r.opened, r.answer, r.got = pk.arg, append(r.back[:0], pk.data...), append(r.took[:0], pk.files...)

	return nil
}
