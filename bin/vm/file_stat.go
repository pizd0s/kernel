package main

import "bytes"

type FileStat struct {
	st *Stat
	id []byte
}

func (r *FileStat) op() uint32 {
	return rFstat
}

func (r *FileStat) unserved() error {
	return EBADF
}

func (r *FileStat) ser(p *Process, b []byte) (uint32, []byte, []*Description) {
	return 0, b, nil
}

func (r *FileStat) des(p *Process, pk *Packet) error {
	dropFiles(pk.files)

	if len(pk.data) > remoteStat+uniqidMax {
		return EIO
	}

	if len(pk.data) > remoteStat {
		r.id = bytes.Clone(pk.data[remoteStat:])
	}

	return decodeStat(pk.data, r.st)
}
