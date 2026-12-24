package main

import (
	"encoding/binary"
	"strings"
	"sync"
)

const (
	objectMagic   = "PZO4"
	objectVersion = 2
	objectPage    = 4096
	objectHeader  = 48
	objectTrailer = 84
)

type DataSeg struct {
	offset uint32
	bytes  []byte
}

type CodeObject struct {
	image  []byte
	head   int
	text   []byte
	rodata []byte

	// dataSegs are the active data segments streamed after the image in PZO4,
	// pointing straight into the object buffer.
	dataSegs []DataSeg

	functions [2]uint32
	defined   map[string][2]uint32
	got       []string
	meta      *Meta
	tables    *GoTables
	regions   func() []Region
}

func readObject(data []byte) *CodeObject {
	le := binary.LittleEndian

	if len(data) < objectPage+objectTrailer || string(data[:4]) != objectMagic || le.Uint32(data[4:]) != objectVersion || string(data[len(data)-4:]) != objectMagic {
		throwFmt("not an object of this kernel's compiler")
	}

	head, text, rodata := le.Uint64(data[8:]), le.Uint64(data[16:]), le.Uint64(data[24:])
	functionsAt, functionsEnd := le.Uint64(data[32:]), le.Uint64(data[40:])

	if head < objectHeader || head%objectPage != 0 || head >= 1<<31 || text >= 1<<31 || rodata >= 1<<31 || functionsAt > functionsEnd || functionsEnd > text {
		throwFmt("malformed object")
	}

	textEnd := head + (max(text, 1)+objectPage-1)&^(objectPage-1)
	imageEnd := textEnd + rodata
	trailerAt := uint64(len(data) - objectTrailer)

	if imageEnd > trailerAt {
		throwFmt("malformed object")
	}

	part := func(k int) []byte {
		at, n := le.Uint64(data[trailerAt+uint64(16*k):]), le.Uint64(data[trailerAt+uint64(16*k+8):])

		if at < imageEnd || at > trailerAt || n > trailerAt-at {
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

	dataAt := le.Uint64(data[trailerAt+64:])
	dataEnd := le.Uint64(data[trailerAt+72:])

	if dataAt < imageEnd || dataAt > dataEnd || dataEnd > trailerAt {
		throwFmt("malformed object")
	}

	at := dataAt
	lastEnd := uint64(0)

	for {
		if at+8 > dataEnd {
			throwFmt("malformed object")
		}

		offset := le.Uint32(data[at:])
		segLen := le.Uint32(data[at+4:])
		at += 8

		if segLen == 0 {
			if offset != 0 || at != dataEnd {
				throwFmt("malformed object")
			}

			break
		}

		m := obj.meta.memory

		if m == nil || uint64(offset) < lastEnd || uint64(offset)+uint64(segLen) > m.min*pageSize || at+uint64(segLen) > dataEnd {
			throwFmt("malformed object")
		}

		obj.dataSegs = append(obj.dataSegs, DataSeg{offset: offset, bytes: data[at : at+uint64(segLen)]})

		if n := len(m.data); n > 0 && m.data[n-1][1] == offset {
			m.data[n-1][1] = offset + segLen
		} else {
			m.data = append(m.data, [2]uint32{offset, offset + segLen})
		}

		at += uint64(segLen)
		lastEnd = uint64(offset) + uint64(segLen)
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

	for _, name := range m.symbols {
		if at := obj.defined[name]; at[0] >= at[1] || at[1] > uint32(len(obj.text)) {
			throwFmt("symbol %s out of the text", name)
		}

		if names, t, ok := parseFuncSymbol(name, symExport, 1); ok {
			m.exports = append(m.exports, ExportMeta{kind: externFunc, name: names[0], sym: name, params: t.params, results: t.results})
		}
	}

	for _, name := range obj.got {
		if names, t, ok := parseFuncSymbol(name, symImport, 2); ok {
			m.imports = append(m.imports, ImportMeta{kind: externFunc, module: names[0], name: names[1], sym: name, params: t.params, results: t.results})
		}
	}
}
