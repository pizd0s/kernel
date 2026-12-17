(module
  (memory 1)
  (global (export "__stack_pointer") (mut i32) (i32.const 32768))
  (global $log (mut i32) (i32.const 0))
  ;; The constant of the way a call took, and the constants of the code
  ;; the ways come to, one of each of its instructions.
  (global $way (mut i32) (i32.const 0))
  (global $end1 (mut i32) (i32.const 0))
  (global $end2 (mut i32) (i32.const 0))
  (global $end3 (mut i32) (i32.const 0))
  (global $end4 (mut i32) (i32.const 0))
  ;; The function the others call takes its argument into the log and
  ;; calls itself: no body goes where it is called, and none of a
  ;; function that calls it goes where that one is called.
  (func $note (param $x i32)
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $x)))
    (if (i32.and (local.get $x) (i32.const 256))
      (then (call $note (i32.xor (local.get $x) (i32.const 256))))))
  ;; BEGIN_FUNCTIONS
  ;; Four ways, three on conditions whose shape says nothing, each with a
  ;; constant of its own that its code ends with, come to the code that
  ;; returns: of a leaf, which has no frame.
  (func $leaf (param $x i32) (param $y i32)
    (block $end
      (if (i32.lt_u (local.get $x) (i32.const 5))
        (then
          (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $y)))
          (global.set $way (i32.const 0x7e11c0d1))
          (br $end)))
      (if (i32.lt_u (local.get $y) (i32.const 5))
        (then
          (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $x)))
          (global.set $way (i32.const 0x7e11c0d2))
          (br $end)))
      (if (i32.eq (local.get $x) (local.get $y))
        (then
          (global.set $log (i32.sub (global.get $log) (local.get $x)))
          (global.set $way (i32.const 0x7e11c0d3))
          (br $end)))
      (global.set $log (i32.add (global.get $log) (i32.const 1)))
      (global.set $way (i32.const 0x7e11c0d4)))
    ;; TAIL
  )
  ;; The function keeps a frame: it calls first, and the values the call
  ;; leaves live are in what the ways take into the log.
  (func $frame (param $x i32) (param $y i32) ;; PARAMETERS
    (local $a i32)
    (call $note (local.get $y))
    (local.set $a ;; VALUE
    )
    (block $end
      (if (i32.lt_u (local.get $x) (i32.const 5))
        (then
          (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
          (global.set $way (i32.const 0x7e11c0d1))
          (br $end)))
      (if (i32.lt_u (local.get $y) (i32.const 5))
        (then
          (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a)))
          (global.set $way (i32.const 0x7e11c0d2))
          (br $end)))
      (if (i32.eq (local.get $x) (local.get $y))
        (then
          (global.set $log (i32.sub (global.get $log) (local.get $a)))
          (global.set $way (i32.const 0x7e11c0d3))
          (br $end)))
      (global.set $log (i32.add (global.get $log) (local.get $a)))
      (global.set $way (i32.const 0x7e11c0d4)))
    ;; TAIL
  )
  ;; The function's result is each way's own value, which the code that
  ;; returns takes its constant into.
  (func $value (param $x i32) (param $y i32) (result i32)
    (local $a i32)
    (local.set $a (i32.rotl (local.get $y) (i32.const 3)))
    (block $end
      (if (i32.lt_u (local.get $x) (i32.const 5))
        (then
          (local.set $a (i32.add (local.get $a) (i32.const 0x7e11c0d1)))
          (br $end)))
      (if (i32.lt_u (local.get $y) (i32.const 5))
        (then
          (local.set $a (i32.xor (local.get $a) (i32.const 0x7e11c0d2)))
          (br $end)))
      (if (i32.eq (local.get $x) (local.get $y))
        (then
          (local.set $a (i32.mul (local.get $a) (i32.const 0x7e11c0d3)))
          (br $end)))
      (local.set $a (i32.or (local.get $a) (i32.const 0x7e11c0d4))))
    (i32.xor (local.get $a) (i32.const 0x4007c0d1)))
  ;; The code that returns calls, the function's only call: the stack is
  ;; checked where that code begins.
  (func $calls (param $x i32) (param $y i32)
    (block $end
      (if (i32.lt_u (local.get $x) (i32.const 5))
        (then
          (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $y)))
          (global.set $way (i32.const 0x7e11c0d1))
          (br $end)))
      (if (i32.lt_u (local.get $y) (i32.const 5))
        (then
          (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $x)))
          (global.set $way (i32.const 0x7e11c0d2))
          (br $end)))
      (if (i32.eq (local.get $x) (local.get $y))
        (then
          (global.set $log (i32.sub (global.get $log) (local.get $x)))
          (global.set $way (i32.const 0x7e11c0d3))
          (br $end)))
      (global.set $log (i32.add (global.get $log) (i32.const 1)))
      (global.set $way (i32.const 0x7e11c0d4)))
    (call $note (i32.const 0x4007c0d1)))
  ;; Three of the ways call, the slow ways of their branches, whose code
  ;; is laid out after the function's.
  (func $slow (param $x i32) (param $y i32)
    (block $end
      (if (i32.lt_u (local.get $x) (i32.const 5))
        (then
          (call $note (local.get $y))
          (global.set $way (i32.const 0x7e11c0d1))
          (br $end)))
      (if (i32.lt_u (local.get $y) (i32.const 5))
        (then
          (call $note (local.get $x))
          (global.set $way (i32.const 0x7e11c0d2))
          (br $end)))
      (if (i32.eq (local.get $x) (local.get $y))
        (then
          (call $note (i32.add (local.get $x) (i32.const 3)))
          (global.set $way (i32.const 0x7e11c0d3))
          (br $end)))
      (global.set $log (i32.add (global.get $log) (i32.const 1)))
      (global.set $way (i32.const 0x7e11c0d4)))
    (global.set $end1 (i32.const 0x4007c0d1)))
  ;; Three of the ways leave a loop, the fourth is the loop's end.
  (func $loops (param $x i32) (param $y i32)
    (local $i i32)
    (block $end
      (loop $next
        (if (i32.lt_u (local.get $x) (i32.const 5))
          (then
            (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $y)))
            (global.set $way (i32.const 0x7e11c0d1))
            (br $end)))
        (if (i32.lt_u (local.get $y) (i32.const 5))
          (then
            (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $x)))
            (global.set $way (i32.const 0x7e11c0d2))
            (br $end)))
        (if (i32.eq (local.get $x) (local.get $y))
          (then
            (global.set $log (i32.sub (global.get $log) (local.get $x)))
            (global.set $way (i32.const 0x7e11c0d3))
            (br $end)))
        (local.set $x (i32.sub (local.get $x) (i32.const 3)))
        (local.set $y (i32.add (local.get $y) (i32.const 1)))
        (local.set $i (i32.add (local.get $i) (i32.const 1)))
        (br_if $next (i32.lt_u (local.get $i) (i32.const 4))))
      (global.set $log (i32.add (global.get $log) (local.get $x)))
      (global.set $way (i32.const 0x7e11c0d4)))
    (global.set $end1 (i32.const 0x4007c0d1))
    (global.set $end2 (i32.const 0x4007c0d2)))
  ;; A table's ways: three of its entries have code of their own, and
  ;; the others, with the default, are the code that returns.
  (func $table (param $x i32) (param $y i32)
    (block $end
      (block $third
        (block $second
          (block $first
            (br_table $first $end $second $end $third $end (local.get $x)))
          (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $y)))
          (global.set $way (i32.const 0x7e11c0d1))
          (br $end))
        (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $y)))
        (global.set $way (i32.const 0x7e11c0d2))
        (br $end))
      (global.set $log (i32.sub (global.get $log) (local.get $y)))
      (global.set $way (i32.const 0x7e11c0d3)))
    (global.set $end1 (i32.const 0x4007c0d1))
    (global.set $end2 (i32.const 0x4007c0d2)))
  ;; The code that returns reads the memory at $p, the function's result:
  ;; an address outside the memory ends the program there.
  (func $loads (param $x i32) (param $y i32) (param $p i32) ;; PARAMETERS
               (result i32)
    (local $a i32)
    (call $note (local.get $y))
    (local.set $a ;; VALUE
    )
    (block $end
      (if (i32.lt_u (local.get $x) (i32.const 5))
        (then
          (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
          (global.set $way (i32.const 0x7e11c0d1))
          (br $end)))
      (if (i32.lt_u (local.get $y) (i32.const 5))
        (then
          (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a)))
          (global.set $way (i32.const 0x7e11c0d2))
          (br $end)))
      (if (i32.eq (local.get $x) (local.get $y))
        (then
          (global.set $log (i32.sub (global.get $log) (local.get $a)))
          (global.set $way (i32.const 0x7e11c0d3))
          (br $end)))
      (global.set $log (i32.add (global.get $log) (local.get $a)))
      (global.set $way (i32.const 0x7e11c0d4)))
    (global.set $end1 (i32.const 0x4007c0d1))
    (i32.load (local.get $p)))
  ;; The code that returns is four instructions, an addition and a test
  ;; of its result among them, which the emitter makes one as it emits
  ;; them: the fourth way, which the shape of its condition says is
  ;; seldom taken, is laid out after that code, and comes back to it.
  (func $folds (param $x i32) (param $y i32)
    (block $end
      (if (i32.lt_u (local.get $x) (i32.const 5))
        (then
          (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $y)))
          (global.set $way (i32.const 0x7e11c0d1))
          (br $end)))
      (if (i32.lt_u (local.get $y) (i32.const 5))
        (then
          (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $x)))
          (global.set $way (i32.const 0x7e11c0d2))
          (br $end)))
      (global.set $way (i32.const 0x7e11c0d3))
      (if (i32.eq (local.get $x) (i32.const 77))
        (then
          (global.set $way (i32.const 0x7e11c0d4)))))
    (global.set $end1 (i32.eqz (i32.add (local.get $x) (i32.const 0x4007c0d1)))))
  ;; The ways come to code that does not return: an instruction, and a
  ;; loop after it.
  (func $joins (param $x i32) (param $y i32)
    (local $i i32)
    (block $end
      (if (i32.lt_u (local.get $x) (i32.const 5))
        (then
          (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $y)))
          (global.set $way (i32.const 0x7e11c0d1))
          (br $end)))
      (if (i32.lt_u (local.get $y) (i32.const 5))
        (then
          (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $x)))
          (global.set $way (i32.const 0x7e11c0d2))
          (br $end)))
      (if (i32.eq (local.get $x) (local.get $y))
        (then
          (global.set $log (i32.sub (global.get $log) (local.get $x)))
          (global.set $way (i32.const 0x7e11c0d3))
          (br $end)))
      (global.set $log (i32.add (global.get $log) (i32.const 1)))
      (global.set $way (i32.const 0x7e11c0d4)))
    (global.set $end1 (i32.const 0x4007c0d1))
    (loop $next
      (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $i)))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br_if $next (i32.lt_u (local.get $i) (i32.const 3))))
    (global.set $end2 (i32.const 0x4007c0d2)))
  ;; The fourth way is a loop's: it ends with a branch to the loop's head,
  ;; three times round, and comes else to the code that returns, by a
  ;; block that is a jump alone.
  (func $forwards (param $x i32) (param $y i32)
    (block $end
      (loop $next
        (if (i32.lt_u (local.get $x) (i32.const 5))
          (then
            (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $y)))
            (global.set $way (i32.const 0x7e11c0d1))
            (br $end)))
        (if (i32.lt_u (local.get $y) (i32.const 5))
          (then
            (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $x)))
            (global.set $way (i32.const 0x7e11c0d2))
            (br $end)))
        (if (i32.eq (local.get $x) (i32.const 77))
          (then
            (global.set $way (i32.const 0x7e11c0d4))
            (global.set $end2 (i32.add (global.get $end2) (i32.const 1)))
            (br_if $next (i32.lt_u (global.get $end2) (i32.const 3)))
            (br $end)))
        (global.set $way (i32.const 0x7e11c0d3))))
    (global.set $end1 (i32.const 0x4007c0d1)))
  ;; The function calls itself $n deep, a value kept over the call, after
  ;; two ways that end it: its frames are walked from where it calls,
  ;; code that follows theirs.
  (func $deep (param $n i32) (param $x i32) (result i32)
    (local $a i32)
    (block $end
      (if (i32.eqz (local.get $n))
        (then
          (local.set $a (i32.add (local.get $x) (i32.const 0x7e11c0d1)))
          (br $end)))
      (if (i32.lt_u (local.get $x) (i32.const 5))
        (then
          (local.set $a (i32.xor (local.get $x) (i32.const 0x7e11c0d2)))
          (br $end)))
      (local.set $a (i32.add (call $deep (i32.sub (local.get $n) (i32.const 1)) (i32.rotl (local.get $x) (i32.const 1))) (local.get $x))))
    (global.set $end1 (i32.add (global.get $end1) (i32.const 1)))
    (i32.xor (local.get $a) (i32.const 0x4007c0d1)))
  ;; END_FUNCTIONS
)
