package main

import "slices"

const noNode = -1

type FitTree struct {
	nodes []FitNode
	spare int32
	root  int32
}

func newFitTree() FitTree {
	return FitTree{spare: noNode, root: noNode}
}

func fitPriority(key uint32) uint32 {
	return key * 2654435761
}

func (t *FitTree) clone() FitTree {
	c := *t

	c.nodes = slices.Clone(t.nodes)

	return c
}

func (t *FitTree) split(n int32, key uint32) (int32, int32) {
	if n == noNode {
		return noNode, noNode
	}

	if t.nodes[n].key < key {
		a, b := t.split(t.nodes[n].right, key)
		t.nodes[n].right = a

		return n, b
	}

	a, b := t.split(t.nodes[n].left, key)
	t.nodes[n].left = b

	return a, n
}

func (t *FitTree) merge(a, b int32) int32 {
	if a == noNode {
		return b
	}

	if b == noNode {
		return a
	}

	if fitPriority(t.nodes[a].key) > fitPriority(t.nodes[b].key) {
		t.nodes[a].right = t.merge(t.nodes[a].right, b)

		return a
	}

	t.nodes[b].left = t.merge(a, t.nodes[b].left)

	return b
}

func (t *FitTree) insert(key, value uint32) {
	n := t.spare

	if n != noNode {
		t.spare = t.nodes[n].left
		t.nodes[n] = FitNode{key, value, noNode, noNode}
	} else {
		n = int32(len(t.nodes))
		t.nodes = append(t.nodes, FitNode{key, value, noNode, noNode})
	}

	a, b := t.split(t.root, key)
	t.root = t.merge(t.merge(a, n), b)
}

func (t *FitTree) remove(key uint32) {
	a, b := t.split(t.root, key)
	m, c := t.split(b, key+1)

	t.nodes[m].left, t.spare = t.spare, m
	t.root = t.merge(a, c)
}

func (t *FitTree) ceil(key uint32) (FitNode, bool) {
	best := int32(noNode)

	for n := t.root; n != noNode; {
		if t.nodes[n].key >= key {
			best, n = n, t.nodes[n].left
		} else {
			n = t.nodes[n].right
		}
	}

	if best == noNode {
		return FitNode{}, false
	}

	return t.nodes[best], true
}

func (t *FitTree) floor(key uint32) (FitNode, bool) {
	best := int32(noNode)

	for n := t.root; n != noNode; {
		if t.nodes[n].key <= key {
			best, n = n, t.nodes[n].right
		} else {
			n = t.nodes[n].left
		}
	}

	if best == noNode {
		return FitNode{}, false
	}

	return t.nodes[best], true
}
