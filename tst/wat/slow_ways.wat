(module
  (type $unary (func (param i32) (result i32)))
  (memory 1)
  (global (export "__stack_pointer") (mut i32) (i32.const 32768))
  (table 2 funcref)
  (elem (i32.const 0) $note $weigh)
  (global $log (mut i32) (i32.const 0))
  (global $tally (mut i32) (i32.const 0))
  ;; The functions the ways call take their argument into the log, the
  ;; order of the calls with it, and call themselves: no body goes where
  ;; they are called, and the call stays a call.
  (func $note (param $x i32) (result i32)
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $x)))
    (if (i32.and (local.get $x) (i32.const 256))
      (then (return (i32.add (call $note (i32.xor (local.get $x) (i32.const 256))) (i32.const 1)))))
    (i32.add (local.get $x) (i32.const 7)))
  (func $weigh (param $x i32) (result i32)
    (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 7)) (local.get $x)))
    (if (i32.gt_u (local.get $x) (i32.const 0x40000000))
      (then (return (i32.add (call $weigh (i32.shr_u (local.get $x) (i32.const 3))) (i32.const 3)))))
    (i32.mul (local.get $x) (i32.const 5)))
  ;; BEGIN_FUNCTIONS
  ;; A way that calls and comes back, the then of an if with no else: the
  ;; other way is the code that follows.
  (func $then_calls (param $x i32) (param $y i32) ;; PARAMETERS
                    (result i32)
    (local $a i32)
    (local.set $a (i32.mul (local.get $y) (i32.const 3)))
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; The else calls, the then goes on with no call.
  (func $else_calls (param $x i32) (param $y i32) ;; PARAMETERS
                    (result i32)
    (local $a i32)
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then (local.set $a (i32.sub (local.get $y) (local.get $x))))
      (else (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A branch goes past the call.
  (func $skips_call (param $x i32) (param $y i32) ;; PARAMETERS
                    (result i32)
    (local $a i32)
    (local.set $a (i32.xor (local.get $y) (i32.const 0x33)))
    (block $on
      (br_if $on (i32.le_s (local.get $x) (local.get $y)))
      (local.set $a (i32.add (local.get $a) (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; Both ways call: neither is the slow one.
  (func $both_call (param $x i32) (param $y i32) ;; PARAMETERS
                   (result i32)
    (local $a i32)
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de)))))
      (else (local.set $a (call $weigh (i32.add (local.get $y) (i32.const 1))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; The way returns what it called for.
  (func $returns_called (param $x i32) (param $y i32) ;; PARAMETERS
                        (result i32)
    (local $a i32)
    (local.set $a (i32.rotl (local.get $y) (i32.const 9)))
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then (return (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; Every path of the way calls, one of two functions: the way is its
  ;; four blocks.
  (func $inner_ways (param $x i32) (param $y i32) ;; PARAMETERS
                    (result i32)
    (local $a i32)
    (local.set $a (i32.add (local.get $x) (local.get $y)))
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then
        (if (i32.and (local.get $x) (i32.const 1))
          (then (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de)))))
          (else (local.set $a (call $weigh (local.get $y)))))
        (local.set $a (i32.shl (local.get $a) (i32.const 1)))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A path of the way calls nothing: the way is none of the slow ones,
  ;; the call within it is one.
  (func $quiet_inside (param $x i32) (param $y i32) ;; PARAMETERS
                      (result i32)
    (local $a i32)
    (local.set $a (i32.sub (local.get $x) (local.get $y)))
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then
        (if (i32.and (local.get $x) (i32.const 1))
          (then (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))))
        (local.set $a (i32.add (local.get $a) (i32.const 0x6007c0de)))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; The way calls and loops.
  (func $way_loops (param $x i32) (param $y i32) ;; PARAMETERS
                   (result i32)
    (local $a i32)
    (local $i i32)
    (local.set $a (i32.xor (local.get $x) (local.get $y)))
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then
        (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))
        (loop $next
          (local.set $a (i32.add (i32.rotl (local.get $a) (i32.const 1)) (local.get $i)))
          (br_if $next (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.const 5))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A way of a loop calls, every fourth time around.
  (func $loop_ways (param $x i32) (param $y i32) ;; PARAMETERS
                   (result i32)
    (local $a i32)
    (local $i i32)
    (local.set $a (local.get $y))
    (loop $next
      (if (i32.and (local.get $i) (i32.const 3))
        (then (local.set $a (i32.add (i32.rotl (local.get $a) (i32.const 3)) (local.get $i))))
        (else (local.set $a (i32.add (local.get $a) (call $note (i32.xor (local.get $i) (i32.const 0x5107c0de)))))))
      (br_if $next (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.and (local.get $x) (i32.const 15)))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A loop that calls each time around, behind a branch.
  (func $loop_calls (param $x i32) (param $y i32) ;; PARAMETERS
                    (result i32)
    (local $a i32)
    (local $i i32)
    (local.set $a (local.get $y))
    (if (i32.and (local.get $x) (i32.const 7))
      (then
        (loop $next
          (local.set $a (call $note (i32.xor (local.get $a) (i32.const 0x5107c0de))))
          (br_if $next (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.and (local.get $x) (i32.const 7)))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; The way calls and leaves its loop: the code after the loop is the
  ;; way's alone, and a loop of its own.
  (func $leaves_loop (param $x i32) (param $y i32) ;; PARAMETERS
                     (result i32)
    (local $a i32)
    (local $i i32)
    (local.set $a (local.get $y))
    (block $done
      (loop $next
        (if (i32.eq (local.get $i) (i32.and (local.get $x) (i32.const 7)))
          (then
            (local.set $a (i32.add (local.get $a) (call $note (i32.xor (local.get $i) (i32.const 0x5107c0de)))))
            (br $done)))
        (local.set $a (i32.add (i32.rotl (local.get $a) (i32.const 3)) (local.get $i)))
        (local.set $i (i32.add (local.get $i) (i32.const 1)))
        (br $next)))
    (local.set $i (i32.const 0))
    (loop $more
      (local.set $a (i32.xor (i32.rotl (local.get $a) (i32.const 5)) (i32.add (local.get $i) (i32.const 0x1e55))))
      (br_if $more (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.const 3))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; The way calls and switches: the dispatch of the switch is a block the
  ;; lowering makes of the way's code.
  (func $way_switches (param $x i32) (param $y i32) ;; PARAMETERS
                      (result i32)
    (local $a i32)
    (local.set $a (i32.mul (local.get $y) (i32.const 7)))
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then
        (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))
        (block $d
          (block $c4
            (block $c3
              (block $c2
                (block $c1
                  (block $c0
                    (br_table $c0 $c1 $c2 $c3 $c4 $d (i32.and (local.get $y) (i32.const 7))))
                  (local.set $a (i32.add (local.get $a) (i32.const 11)))
                  (br $d))
                (local.set $a (i32.xor (local.get $a) (i32.const 22)))
                (br $d))
              (local.set $a (i32.sub (local.get $a) (i32.const 33)))
              (br $d))
            (local.set $a (i32.rotl (local.get $a) (i32.const 4)))
            (br $d))
          (local.set $a (i32.mul (local.get $a) (i32.const 55))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; The way calls and reads and writes memory at addresses a constant
  ;; apart, which the compiler checks once for all in a copy of the
  ;; accesses, and each by itself in another: the copies are blocks made
  ;; of the way's code.
  (func $way_checks (param $x i32) (param $y i32) ;; PARAMETERS
                    (result i32)
    (local $a i32)
    (local.set $a (i32.xor (local.get $x) (i32.const 0x1234)))
    (if (i32.and (local.get $x) (i32.const 1))
      (then
        (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))
        (i32.store (i32.add (local.get $y) (i32.const 5000)) (local.get $a))
        (i32.store (i32.add (local.get $y) (i32.const 5008)) (local.get $x))
        (local.set $a (i32.add (i32.load (i32.add (local.get $y) (i32.const 5002))) (i32.load (i32.add (local.get $y) (i32.const 5006)))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; Two comparisons decide the way, each with a jump of its own.
  (func $pair_ways (param $x i32) (param $y i32) ;; PARAMETERS
                   (result i32)
    (local $a i32)
    (local.set $a (i32.add (local.get $x) (i32.const 77)))
    (if (i32.and (i32.gt_s (local.get $x) (local.get $y)) (i32.ne (local.get $y) (i32.const 3)))
      (then (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))))
    (if (i32.or (i32.lt_s (local.get $x) (i32.const 4)) (i32.eq (local.get $y) (i32.const 7)))
      (then (local.set $a (i32.xor (local.get $a) (i32.const 0x55))))
      (else (local.set $a (i32.add (local.get $a) (call $weigh (i32.xor (local.get $y) (i32.const 0x5207c0de)))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; The way is a row of branches before its call, a few or more than the
  ;; compiler follows, each with a way that counts in a global.
  (func $long_way (param $x i32) (param $y i32) ;; PARAMETERS
                  (result i32)
    (local $a i32)
    (local.set $a (i32.xor (local.get $y) (i32.const 0x99)))
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then
        ;; STEPS
        (local.set $a (call $note (i32.xor (i32.add (local.get $a) (global.get $tally)) (i32.const 0x5107c0de))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A way that calls within one that calls.
  (func $way_in_way (param $x i32) (param $y i32) ;; PARAMETERS
                    (result i32)
    (local $a i32)
    (local.set $a (i32.mul (local.get $x) (i32.const 9)))
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then
        (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))
        (if (i32.and (local.get $a) (i32.const 2))
          (then (local.set $a (i32.add (local.get $a) (call $weigh (local.get $y))))))
        (local.set $a (i32.xor (local.get $a) (i32.const 0x77)))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; The way calls one of the table's functions.
  (func $indirect_way (param $x i32) (param $y i32) ;; PARAMETERS
                      (result i32)
    (local $a i32)
    (local.set $a (i32.sub (local.get $y) (i32.const 21)))
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then (local.set $a (call_indirect (type $unary) (i32.xor (local.get $x) (i32.const 0x5107c0de)) (i32.and (local.get $y) (i32.const 1))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; Two ways, one after the other.
  (func $two_ways (param $x i32) (param $y i32) ;; PARAMETERS
                  (result i32)
    (local $a i32)
    (local.set $a (i32.add (local.get $x) (local.get $y)))
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))))
    (local.set $a (i32.rotl (local.get $a) (i32.const 11)))
    (if (i32.and (local.get $y) (i32.const 1))
      (then (local.set $a (i32.xor (local.get $a) (call $weigh (i32.xor (local.get $y) (i32.const 0x5207c0de)))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A float and a wide integer wait in the function for the code after
  ;; the way, which the call within the way leaves no register for.
  (func $values_cross (param $x i32) (param $y i32) ;; PARAMETERS
                      (result i32)
    (local $a i32)
    (local $f f64)
    (local $w i64)
    (local.set $f (f64.mul (f64.convert_i32_s (local.get $y)) (f64.const 1.5)))
    (local.set $w (i64.mul (i64.extend_i32_u (local.get $x)) (i64.const 0x100000001)))
    (local.set $a (i32.xor (local.get $x) (i32.const 0x4d)))
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then
        (local.set $a (call $note (i32.xor (local.get $x) (i32.const 0x5107c0de))))
        (local.set $f (f64.add (local.get $f) (f64.convert_i32_u (local.get $a))))))
    (local.set $a (i32.add (i32.add (local.get $a) (i32.trunc_sat_f64_s (local.get $f)))
                           (i32.wrap_i64 (i64.shr_u (i64.add (local.get $w) (i64.extend_i32_u (local.get $a))) (i64.const 29)))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A way that traps: the trap is its only block.
  (func $trap_way (param $x i32) (param $y i32) ;; PARAMETERS
                  (result i32)
    (local $a i32)
    (local.set $a (i32.add (i32.rotl (local.get $x) (i32.const 13)) (local.get $y)))
    (if (i32.eq (local.get $x) (i32.const 0x7ead7ead))
      (then
        (global.set $log (i32.const 0x7ead))
        (unreachable)))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; END_FUNCTIONS
)
