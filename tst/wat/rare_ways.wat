(module
  (memory 1)
  (global (export "__stack_pointer") (mut i32) (i32.const 32768))
  (global $log (mut i32) (i32.const 0))
  ;; The function each of the others calls first takes its argument into
  ;; the log and calls itself: no body goes where it is called, and none
  ;; of a function that calls it goes where that one is called.
  (func $note (param $x i32)
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $x)))
    (if (i32.and (local.get $x) (i32.const 256))
      (then (call $note (i32.xor (local.get $x) (i32.const 256))))))
  ;; BEGIN_FUNCTIONS
  ;; The then of an if with no else, one block with its constant: the
  ;; code that follows, with a constant of its own, is the other way.
  (func $then (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
              (result i32)
    (local $a i32)
    (call $note (local.get $y))
    (local.set $a (i32.rotl (local.get $y) (i32.const 3)))
    (if ;; CONDITION
      (then
        (local.set $a (i32.add (local.get $a) (i32.const 0x7e11c0de)))
        (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a)))))
    (local.set $a (i32.xor (local.get $a) (i32.const 0x4007c0de)))
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
    ;; RESULT
  )
  ;; The then has two ways of its own, which meet before it comes back.
  (func $region (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
                (result i32)
    (local $a i32)
    (call $note (local.get $y))
    (local.set $a (i32.rotl (local.get $y) (i32.const 3)))
    (if ;; CONDITION
      (then
        (if (i32.lt_u (local.get $y) (i32.const 5))
          (then
            (local.set $a (i32.add (local.get $a) (i32.const 0x7e11c0de)))
            (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a))))
          (else
            (local.set $a (i32.mul (local.get $a) (i32.const 5)))
            (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))))
        (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 7)) (local.get $y)))))
    (local.set $a (i32.xor (local.get $a) (i32.const 0x4007c0de)))
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
    ;; RESULT
  )
  ;; A branch goes past the code when the condition holds.
  (func $skips (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
               (result i32)
    (local $a i32)
    (call $note (local.get $y))
    (local.set $a (i32.rotl (local.get $y) (i32.const 3)))
    (block $on
      (br_if $on ;; CONDITION
      )
      (local.set $a (i32.add (local.get $a) (i32.const 0x7e11c0de)))
      (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a))))
    (local.set $a (i32.xor (local.get $a) (i32.const 0x4007c0de)))
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
    ;; RESULT
  )
  ;; The if is in a loop, four times around, and so is the code that
  ;; follows it; the values the condition reads are other ones each time.
  (func $loops (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
               (result i32)
    (local $a i32)
    (local $i i32)
    (call $note (local.get $y))
    (local.set $a (local.get $y))
    (loop $next
      (if ;; CONDITION
        (then
          (local.set $a (i32.add (i32.rotl (local.get $a) (i32.const 5)) (i32.const 0x7e11c0de)))
          (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a)))))
      (local.set $a (i32.xor (local.get $a) (i32.const 0x4007c0de)))
      (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
      (local.set $x (i32.add (local.get $x) (i32.const 37)))
      (local.set $y (i32.add (local.get $y) (i32.const 1)))
      (local.set $w (i64.add (local.get $w) (i64.const 0x7fffffff80000003)))
      (br_if $next (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.const 4))))
    ;; RESULT
  )
  ;; The if is the then of another: the code that follows both is entered
  ;; from each.
  (func $inner (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
               (result i32)
    (local $a i32)
    (call $note (local.get $y))
    (local.set $a (i32.rotl (local.get $y) (i32.const 3)))
    (if (i32.lt_u (local.get $y) (i32.const 0x80000000))
      (then
        (if ;; CONDITION
          (then
            (local.set $a (i32.add (local.get $a) (i32.const 0x7e11c0de)))
            (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a)))))))
    (local.set $a (i32.xor (local.get $a) (i32.const 0x4007c0de)))
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
    ;; RESULT
  )
  ;; An if with an else: the two ways meet after both, each with its
  ;; constant.
  (func $ways (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
              (result i32)
    (local $a i32)
    (call $note (local.get $y))
    (local.set $a (i32.rotl (local.get $y) (i32.const 3)))
    (if ;; CONDITION
      (then
        (local.set $a (i32.add (local.get $a) (i32.const 0x7e11c0de)))
        (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a))))
      (else
        (local.set $a (i32.xor (i32.mul (local.get $a) (i32.const 3)) (i32.const 0x0e15c0de)))
        (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))))
    (local.set $a (i32.xor (local.get $a) (i32.const 0x4007c0de)))
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
    ;; RESULT
  )
  ;; The then is a long row of ifs, each with its change of the log,
  ;; before it comes back.
  (func $long (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
              (result i32)
    (local $a i32)
    (call $note (local.get $y))
    (local.set $a (i32.rotl (local.get $y) (i32.const 3)))
    (if ;; CONDITION
      (then
        (local.set $a (i32.add (local.get $a) (i32.const 0x7e11c0de)))
        ;; ROW
      ))
    (local.set $a (i32.xor (local.get $a) (i32.const 0x4007c0de)))
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
    ;; RESULT
  )
  ;; The branch leaves a loop, four times around at most, past the code
  ;; that stays in it: the code that follows the loop is entered from the
  ;; branch and from the loop's end.
  (func $exits (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
               (result i32)
    (local $a i32)
    (local $i i32)
    (call $note (local.get $y))
    (local.set $a (local.get $y))
    (block $out
      (loop $next
        (br_if $out ;; CONDITION
        )
        (local.set $a (i32.add (i32.rotl (local.get $a) (i32.const 5)) (i32.const 0x7e11c0de)))
        (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a)))
        (local.set $x (i32.add (local.get $x) (i32.const 37)))
        (local.set $y (i32.add (local.get $y) (i32.const 1)))
        (local.set $w (i64.add (local.get $w) (i64.const 0x7fffffff80000003)))
        (br_if $next (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.const 4)))))
    (local.set $a (i32.xor (local.get $a) (i32.const 0x4007c0de)))
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
    ;; RESULT
  )
  ;; The branch goes around a loop again, four times at most, past the
  ;; code that ends a time around: both come to the loop's start, which
  ;; is behind them.
  (func $again (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
               (result i32)
    (local $a i32)
    (local $i i32)
    (call $note (local.get $y))
    (local.set $a (local.get $y))
    (loop $next
      (if (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.const 5))
        (then
          (local.set $x (i32.add (local.get $x) (i32.const 37)))
          (local.set $y (i32.add (local.get $y) (i32.const 1)))
          (local.set $w (i64.add (local.get $w) (i64.const 0x7fffffff80000003)))
          (br_if $next ;; CONDITION
          )
          (local.set $a (i32.add (i32.rotl (local.get $a) (i32.const 5)) (i32.const 0x7e11c0de)))
          (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a)))
          (br $next))))
    (local.set $a (i32.xor (local.get $a) (i32.const 0x4007c0de)))
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
    ;; RESULT
  )
  ;; The branch is a loop's own and its then the loop's code, around to
  ;; the branch again, four times at most: it comes to the loop that
  ;; follows, twice around, by the branch alone.
  (func $twice (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
               (result i32)
    (local $a i32)
    (local $i i32)
    (local $j i32)
    (call $note (local.get $y))
    (local.set $a (local.get $y))
    (block $done
      (loop $next
        (br_if $done (i32.gt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.const 4)))
        (if ;; CONDITION
          (then
            (local.set $a (i32.add (i32.rotl (local.get $a) (i32.const 5)) (i32.const 0x7e11c0de)))
            (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a)))
            (local.set $x (i32.add (local.get $x) (i32.const 37)))
            (local.set $y (i32.add (local.get $y) (i32.const 1)))
            (local.set $w (i64.add (local.get $w) (i64.const 0x7fffffff80000003)))
            (br $next))))
      (loop $second
        (local.set $a (i32.add (i32.rotl (local.get $a) (i32.const 7)) (local.get $y)))
        (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 7)) (local.get $a)))
        (br_if $second (i32.lt_u (local.tee $j (i32.add (local.get $j) (i32.const 1))) (i32.const 2)))))
    (local.set $a (i32.xor (local.get $a) (i32.const 0x4007c0de)))
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
    ;; RESULT
  )
  ;; The if is the then of another, and its then leaves the function or
  ;; calls and comes back: the code that calls is the slow way of its
  ;; branch, laid out after the function's, and the then comes back by it
  ;; alone.
  (func $slow (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
              (result i32)
    (local $a i32)
    (call $note (local.get $y))
    (local.set $a (i32.rotl (local.get $y) (i32.const 3)))
    (if (i32.lt_u (local.get $y) (i32.const 0x80000000))
      (then
        (if ;; CONDITION
          (then
            (local.set $a (i32.add (local.get $a) (i32.const 0x7e11c0de)))
            (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a)))
            (if (i32.lt_u (local.get $y) (i32.const 5))
              (then (return (local.get $a))))
            (call $note (local.get $a))))
        (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 7)) (local.get $y)))))
    (local.set $a (i32.xor (local.get $a) (i32.const 0x4007c0de)))
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
    ;; RESULT
  )
  ;; END_FUNCTIONS
)
