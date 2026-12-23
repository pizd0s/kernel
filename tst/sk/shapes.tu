# For tst/sk/gc.sk: unions of all bin/shiton/unions.py has.

union("Tree",
    doc="An expression: what a sum of it is.",
    variants={
        "Leaf": ["number: u32"],
        "Sum": ["of: Vec<Tree>"],
        "Twice": ["of: Tree"],
        "Nothing": [],
    },
    choose=["fn count(all: *mut Counting, t: *Tree, by: u32) -> u32"],
)

union("Mark",
    fields=["line: u32", "name: *Text"],
    variants={
        "Begin": ["deep: u32"],
        "End": [],
    },
    choose=["fn say(m: *Mark, to: *mut Buffer) throws"],
)
