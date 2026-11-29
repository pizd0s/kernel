package main

import "bytes"

// Strings are the strings of a vector, an exec's arguments or its
// environment, as a program's start has them in its memory: their bytes
// one after another, each with its NUL, and how many they are.
type Strings struct {
	bytes []byte
	count int
}

func stringsOf(list []string) Strings {
	size := 0

	for _, s := range list {
		size += len(s) + 1
	}

	out := Strings{bytes: make([]byte, 0, size), count: len(list)}

	for _, s := range list {
		out.bytes = append(append(out.bytes, s...), 0)
	}

	return out
}

// first is the first of the strings, without its NUL; nil of none.
func (s Strings) first() []byte {
	if s.count == 0 {
		return nil
	}

	return s.bytes[:bytes.IndexByte(s.bytes, 0)]
}

// list are the strings each on its own.
func (s Strings) list() []string {
	out := make([]string, 0, s.count)

	for rest := s.bytes; len(rest) > 0; {
		n := bytes.IndexByte(rest, 0)

		out = append(out, string(rest[:n]))
		rest = rest[n+1:]
	}

	return out
}
