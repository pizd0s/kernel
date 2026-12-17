(module
  (tag $e (param i32))
  (memory 1)
  (global (export "__stack_pointer") (mut i32) (i32.const 32768))
  (global $log (mut i32) (i32.const 0))
  ;; raise takes its argument into the log, the order of the calls with
  ;; it, and throws an odd one; note takes it and calls itself. Neither
  ;; has a body that goes where it is called.
  (func $raise (param $x i32) (result i32)
    (global.set $log (i32.add (i32.mul (global.get $log) (i32.const 31)) (local.get $x)))
    (if (i32.and (local.get $x) (i32.const 1))
      (then (throw $e (local.get $x))))
    (i32.add (local.get $x) (i32.const 7)))
  (func $note (param $x i32) (result i32)
    (global.set $log (i32.xor (i32.rotl (global.get $log) (i32.const 7)) (local.get $x)))
    (if (i32.and (local.get $x) (i32.const 256))
      (then (return (i32.add (call $note (i32.xor (local.get $x) (i32.const 256))) (i32.const 1)))))
    (i32.add (local.get $x) (i32.const 5)))
  ;; A way that throws, in a function with nothing to catch it: the slow
  ;; one, as a way that traps is.
  (func $throws (param $x i32) (param $y i32) (result i32)
    (if (i32.gt_s (local.get $x) (local.get $y))
      (then (throw $e (i32.add (local.get $x) (local.get $y)))))
    (i32.sub (local.get $y) (local.get $x)))
  ;; BEGIN_FUNCTIONS
  ;; The handler switches on what it caught: the dispatch of the switch is
  ;; a block the lowering makes of the handler's code, which only the
  ;; exception reaches.
  (func $handler_switches (param $x i32) (param $y i32) ;; PARAMETERS
                          (result i32)
    (local $a i32)
    (block $done
      (local.set $a
        (block $caught (result i32)
          (try_table (catch $e $caught)
            (local.set $a (i32.add (call $raise (local.get $x)) (local.get $y)))
            (br $done))
          (unreachable)))
      (local.set $a (i32.xor (local.get $a) (i32.const 0x7007c0de)))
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
        (local.set $a (i32.mul (local.get $a) (i32.const 55)))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A way of the try_table's code calls, and its call may throw.
  (func $way_raises (param $x i32) (param $y i32) ;; PARAMETERS
                    (result i32)
    (local $a i32)
    (block $done
      (local.set $a
        (block $caught (result i32)
          (try_table (catch $e $caught)
            (local.set $a (i32.mul (local.get $y) (i32.const 3)))
            (if (i32.gt_s (local.get $x) (local.get $y))
              (then (local.set $a (i32.add (local.get $a) (call $raise (i32.xor (local.get $x) (i32.const 0x5107c0de)))))))
            (local.set $a (i32.add (local.get $a) (i32.const 0x1e55)))
            (br $done))
          (unreachable)))
      (local.set $a (i32.sub (i32.const 0x7007c0de) (local.get $a))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; The handler has a way that calls and one that does not.
  (func $handler_ways (param $x i32) (param $y i32) ;; PARAMETERS
                      (result i32)
    (local $a i32)
    (block $done
      (local.set $a
        (block $caught (result i32)
          (try_table (catch $e $caught)
            (local.set $a (i32.add (call $raise (local.get $x)) (local.get $y)))
            (br $done))
          (unreachable)))
      (local.set $a (i32.xor (local.get $a) (i32.const 0x7007c0de)))
      (if (i32.and (local.get $y) (i32.const 2))
        (then (local.set $a (i32.add (local.get $a) (call $note (local.get $y)))))
        (else (local.set $a (i32.rotl (local.get $a) (i32.const 7))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A call's exception and a throw of the function's own, a jump to the
  ;; handler from a way of its code.
  (func $way_throws (param $x i32) (param $y i32) ;; PARAMETERS
                    (result i32)
    (local $a i32)
    (block $done
      (local.set $a
        (block $caught (result i32)
          (try_table (catch $e $caught)
            (local.set $a (call $throws (local.get $x) (local.get $y)))
            (if (i32.and (local.get $a) (i32.const 4))
              (then (throw $e (i32.xor (local.get $a) (i32.const 0x5107c0de)))))
            (br $done))
          (unreachable)))
      (local.set $a (i32.xor (local.get $a) (i32.const 0x7007c0de))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A loop catches what each of its calls throws and goes on.
  (func $loop_catches (param $x i32) (param $y i32) ;; PARAMETERS
                      (result i32)
    (local $a i32)
    (local $i i32)
    (local.set $a (local.get $y))
    (loop $next
      (block $on
        (local.set $a
          (i32.add
            (local.get $a)
            (block $caught (result i32)
              (try_table (catch $e $caught)
                (local.set $a (i32.add (local.get $a) (call $raise (i32.add (local.get $x) (local.get $i)))))
                (br $on))
              (unreachable))))
        (local.set $a (i32.xor (local.get $a) (i32.const 0x7007c0de))))
      (local.set $a (i32.rotl (local.get $a) (i32.const 3)))
      (br_if $next (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (i32.const 6))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A handler within a try_table: its call's exception is the outer
  ;; handler's.
  (func $nested (param $x i32) (param $y i32) ;; PARAMETERS
                (result i32)
    (local $a i32)
    (block $done
      (local.set $a
        (block $outer (result i32)
          (try_table (catch $e $outer)
            (local.set $a
              (block $inner (result i32)
                (try_table (catch $e $inner)
                  (local.set $a (call $raise (local.get $x)))
                  (br $done))
                (unreachable)))
            (local.set $a (i32.add (local.get $a) (call $raise (local.get $y))))
            (br $done))
          (unreachable)))
      (local.set $a (i32.xor (local.get $a) (i32.const 0x7007c0de))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; Two calls of a try_table have one handler, which each call's exception
  ;; comes to through a block of the call's own.
  (func $calls_caught (param $x i32) (param $y i32) ;; PARAMETERS
                      (result i32)
    (local $a i32)
    (block $done
      (local.set $a
        (block $caught (result i32)
          (try_table (catch $e $caught)
            (local.set $a (call $raise (local.get $x)))
            (local.set $a (i32.add (local.get $a) (call $raise (local.get $y))))
            (local.set $a (i32.mul (local.get $a) (i32.const 0x1e55)))
            (br $done))
          (unreachable)))
      (local.set $a (i32.xor (local.get $a) (i32.const 0x7007c0de))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A handler's calls throw to the handler around it: the code a call
  ;; returns to follows the call, and what catches its exception is after
  ;; it.
  (func $handler_raises (param $x i32) (param $y i32) ;; PARAMETERS
                        (result i32)
    (local $a i32)
    (block $done
      (local.set $a
        (block $outer (result i32)
          (try_table (catch $e $outer)
            (local.set $a
              (block $inner (result i32)
                (try_table (catch $e $inner)
                  (local.set $a (i32.add (call $raise (local.get $x)) (local.get $y)))
                  (br $done))
                (unreachable)))
            (local.set $a (i32.add (local.get $a) (call $raise (local.get $y))))
            (local.set $a (i32.add (local.get $a) (call $raise (i32.shr_u (local.get $x) (i32.const 1)))))
            (local.set $a (i32.xor (local.get $a) (i32.const 0x7107c0de)))
            (br $done))
          (unreachable)))
      (local.set $a (i32.xor (local.get $a) (i32.const 0x7007c0de))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; The handler reads and writes memory at addresses a constant apart,
  ;; which the compiler checks once for all in a copy of the accesses.
  (func $handler_checks (param $x i32) (param $y i32) ;; PARAMETERS
                        (result i32)
    (local $a i32)
    (block $done
      (local.set $a
        (block $caught (result i32)
          (try_table (catch $e $caught)
            (local.set $a (i32.add (call $raise (local.get $x)) (i32.const 0x1e55)))
            (br $done))
          (unreachable)))
      (local.set $a (i32.xor (local.get $a) (i32.const 0x7007c0de)))
      (i32.store (i32.add (local.get $y) (i32.const 5000)) (local.get $a))
      (i32.store (i32.add (local.get $y) (i32.const 5008)) (local.get $x))
      (local.set $a (i32.add (i32.load (i32.add (local.get $y) (i32.const 5002))) (i32.load (i32.add (local.get $y) (i32.const 5006))))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; A float and a wide integer wait across the call for the code after
  ;; the handler, and the handler reads the float.
  (func $values_caught (param $x i32) (param $y i32) ;; PARAMETERS
                       (result i32)
    (local $a i32)
    (local $f f64)
    (local $w i64)
    (local.set $f (f64.mul (f64.convert_i32_s (local.get $y)) (f64.const 1.5)))
    (local.set $w (i64.mul (i64.extend_i32_u (local.get $x)) (i64.const 0x100000001)))
    (block $done
      (local.set $a
        (block $caught (result i32)
          (try_table (catch $e $caught)
            (local.set $a (i32.add (call $raise (local.get $x)) (local.get $y)))
            (br $done))
          (unreachable)))
      (local.set $a (i32.xor (local.get $a) (i32.const 0x7007c0de)))
      (local.set $f (f64.add (local.get $f) (f64.convert_i32_u (local.get $a)))))
    (local.set $a (i32.add (i32.add (local.get $a) (i32.trunc_sat_f64_s (local.get $f)))
                           (i32.wrap_i64 (i64.shr_u (i64.add (local.get $w) (i64.extend_i32_u (local.get $a))) (i64.const 29)))))
    (local.set $a (i32.add (local.get $a) (i32.const 0x4007c0de)))
    ;; RESULT
  )
  ;; END_FUNCTIONS
)
