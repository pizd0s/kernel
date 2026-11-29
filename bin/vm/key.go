package main

type Key struct {
	used       bool
	destructor uint32
}

// Keys are the keys of pthread_key_create and the thread's values of
// them, which a process has from its first key on.
type Keys struct {
	keys   [PTHREAD_KEYS_MAX]Key
	values [PTHREAD_KEYS_MAX]uint32
}

// clone is a copy of the keys, a child's of its parent's; nil of none.
func (k *Keys) clone() *Keys {
	if k == nil {
		return nil
	}

	c := *k

	return &c
}
