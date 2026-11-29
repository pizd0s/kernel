package main

import (
	"encoding/binary"
	"strings"
	"sync"
)

const (
	objectMagic  = "PZO1"
	objectPage   = 4096
	objectHeader = 136
)

type CodeObject struct {
	image  []byte
	head   int
	text   []byte
	rodata []byte

	// data are the active data segments' bytes, one after another, which
	// start copies to the description's places of them.
	data []byte

	functions [2]uint32
	defined   map[string][2]uint32
	got       []string
	meta      *Meta
	tables    *GoTables
	regions   func() []Region
}

func readObject(data []byte) *CodeObject {
	le := binary.LittleEndian

	if len(data) < objectPage || string(data[:4]) != objectMagic || le.Uint64(data[8:]) != uint64(len(data)) {
		throwFmt("not an object of this kernel's compiler")
	}

	head, text, rodata := le.Uint64(data[16:]), le.Uint64(data[24:]), le.Uint64(data[32:])
	functionsAt, functionsEnd := le.Uint64(data[40:]), le.Uint64(data[48:])

	if head < objectHeader || head%objectPage != 0 || head >= 1<<31 || text >= 1<<31 || rodata >= 1<<31 || functionsAt > functionsEnd || functionsEnd > text {
		throwFmt("malformed object")
	}

	textEnd := head + (max(text, 1)+objectPage-1)&^(objectPage-1)
	imageEnd := textEnd + rodata

	if imageEnd > uint64(len(data)) {
		throwFmt("malformed object")
	}

	part := func(k int) []byte {
		at, n := le.Uint64(data[56+16*k:]), le.Uint64(data[64+16*k:])

		if at < imageEnd || at > uint64(len(data)) || n > uint64(len(data))-at {
			throwFmt("malformed object")
		}

		return data[at : at+n]
	}

	obj := &CodeObject{image: data[:imageEnd], head: int(head), text: data[head : head+text], rodata: data[textEnd:imageEnd], functions: [2]uint32{uint32(functionsAt), uint32(functionsEnd)}}
	obj.tables = readTables(part(0), part(1), int(text))

	if got := part(2); len(got) > 0 {
		if got[len(got)-1] != 0 {
			throwFmt("malformed object")
		}

		obj.got = strings.Split(string(got[:len(got)-1]), "\x00")
	}

	if objectHeader+8*uint64(len(obj.got)) > head {
		throwFmt("malformed object")
	}

	obj.meta = decodeNote(part(3))
	obj.data = part(4)

	size := uint64(0)

	if m := obj.meta.memory; m != nil {
		for _, r := range m.data {
			size += uint64(r[1] - r[0])
		}
	}

	if size != uint64(len(obj.data)) {
		throwFmt("malformed object")
	}

	if m := obj.meta; m.functionCount != 0 && (m.functions%descBytes != 0 || uint64(m.functions)+uint64(m.functionCount)*descBytes > uint64(len(obj.rodata))) {
		throwFmt("invalid function descriptors")
	}
	obj.defined = obj.meta.defined
	obj.regions = sync.OnceValue(obj.tables.regions)
	obj.describe()

	return obj
}

func (obj *CodeObject) describe() {
	m := obj.meta

	m.init = symInit

	for _, name := range m.symbols {
		if at := obj.defined[name]; at[0] >= at[1] || at[1] > uint32(len(obj.text)) {
			throwFmt("symbol %s out of the text", name)
		}

		if names, t, ok := parseFuncSymbol(name, symExport, 1); ok {
			m.exports = append(m.exports, ExportMeta{kind: externFunc, name: names[0], sym: name, params: t.params, results: t.results})
		}
	}

	if _, ok := obj.defined[symInit]; !ok {
		throwFmt("no %s", symInit)
	}

	for _, name := range obj.got {
		if names, t, ok := parseFuncSymbol(name, symImport, 2); ok {
			m.imports = append(m.imports, ImportMeta{kind: externFunc, module: names[0], name: names[1], sym: name, params: t.params, results: t.results})
		}
	}
}
