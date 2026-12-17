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
  ;; The two ways of an if, each with its constant and its change of the
  ;; log: the then's code is the first of them in the module.
  (func $ways (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
              (result i32)
    (local $a i32)
    (call $note (local.get $y))
    (if ;; CONDITION
      (then
        (local.set $a (i32.add (local.get $y) (i32.const 0x7e11c0de)))
        (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a))))
      (else
        (local.set $a (i32.xor (local.get $y) (i32.const 0x0e15c0de)))
        (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))))
    ;; RESULT
  )
  ;; The then leaves the function: the other way is the code that follows.
  (func $leaves (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
                (result i32)
    (local $a i32)
    (call $note (local.get $y))
    (local.set $a (i32.rotl (local.get $x) (i32.const 3)))
    (if ;; CONDITION
      (then
        (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $y)))
        (return (i32.add (local.get $a) (i32.const 0x7e11c0de)))))
    (local.set $a (i32.add (local.get $a) (i32.xor (local.get $y) (i32.const 0x0e15c0de))))
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
    ;; RESULT
  )
  ;; The ways are in a loop, four times around, the values the condition
  ;; reads other ones each time.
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
          (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a))))
        (else
          (local.set $a (i32.mul (i32.xor (local.get $a) (i32.const 0x0e15c0de)) (i32.const 3)))
          (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))))
      (local.set $x (i32.add (local.get $x) (i32.const 37)))
      (local.set $y (i32.add (local.get $y) (i32.const 1)))
      (local.set $w (i64.add (local.get $w) (i64.const 0x7fffffff80000003)))
      (br_if $next (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.const 4))))
    ;; RESULT
  )
  ;; The two tests reach the same part of the loop. The exit of the
  ;; second test appears before that code in the module.
  (func $guard (param $x i32) (param $y i32) (param $w i64) ;; PARAMETERS
               (result i32)
    (local $a i32)
    (local $i i32)
    (call $note (local.get $y))
    (local.set $a (local.get $y))
    (block $done
      (loop $next
        (block $go
          (br_if $go ;; CONDITION
          )
          (br_if $go (i32.ne (i32.and (local.get $x) (i32.const 3)) (local.get $i)))
          (local.set $a (i32.xor (local.get $a) (i32.const 0x0e15c0de)))
          (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $a)))
          (br $done))
        (local.set $a (i32.add (i32.rotl (local.get $a) (i32.const 5)) (i32.const 0x7e11c0de)))
        (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 5)) (local.get $a)))
        (local.set $x (i32.add (local.get $x) (i32.const 38)))
        (local.set $y (i32.add (local.get $y) (i32.const 1)))
        (local.set $w (i64.add (local.get $w) (i64.const 0x7fffffff80000003)))
        (br_if $next (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.const 4)))))
    ;; RESULT
  )
  ;; END_FUNCTIONS
)
