(module
  (memory 1)
  (global (export "__stack_pointer") (mut i32) (i32.const 32768))
  (global $tag (mut i32) (i32.const 0))
  ;; BEGIN_FUNCTION
  (func $flags (param $x i32) (param $y i32) (param $p i32) (param $q i32) ;; PARAMETERS
               (result i32)
    (local $c i32)
    (local $a i32)
    (local $b i32)
    (local $m i32)
    ;; A condition made a register's 0 or 1 is read by two selects and
    ;; kept: the selects read it as the flags left it, and a compare of
    ;; theirs follows them.
    (local.set $c (;; COMPARE
                   (local.get $x) (local.get $y)))
    (local.set $a (select (local.get $p) (local.get $q) (local.get $c)))
    (local.set $b (select (local.get $q) (local.get $p) (local.get $c)))
    (i32.store (i32.const 4096) (local.get $c))
    (if (i32.lt_s (local.get $a) (local.get $b))
      (then (global.set $tag (i32.const 3)))
      (else (global.set $tag (i32.const 5))))
    ;; The same condition decides a branch of its own.
    (if (local.get $c)
      (then (global.set $tag (i32.add (global.get $tag) (i32.const 16)))))
    ;; A result of an operation, kept, decides a branch by its zero or its
    ;; sign: the operation's flags are a test's but for what an add or a
    ;; sub leaves of the carry and the overflow.
    (local.set $m ;; OPERATION
    )
    (i32.store (i32.const 4100) (local.get $m))
    (if (;; TEST
         (local.get $m))
      (then (global.set $tag (i32.add (global.get $tag) (i32.const 64)))))
    ;; A switch on the value less one has its first case apart.
    (block $d
      (block $c3
        (block $c2
          (block $c1
            (block $c0
              (br_table $c0 $c1 $c2 $c3 $c1 $c2 $d (i32.sub (local.get $y) (i32.const 1))))
            (global.set $tag (i32.add (global.get $tag) (i32.const 256)))
            (br $d))
          (global.set $tag (i32.add (global.get $tag) (i32.const 512)))
          (br $d))
        (global.set $tag (i32.add (global.get $tag) (i32.const 1024)))
        (br $d))
      (global.set $tag (i32.add (global.get $tag) (i32.const 2048))))
    ;; RESULT
  )
  ;; END_FUNCTION
)
