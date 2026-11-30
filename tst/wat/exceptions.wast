;; Exceptions: what a try_table catches of what a throw raises, in its own
;; function and below the calls within it, and what an exception leaves
;; as it was on its way (tst/test_exceptions.py).

(module
  (tag $e (param i32))
  (tag $n)
  (tag $other (param i32))
  (memory 1)
  (global $depth (mut i32) (i32.const 0))
  (type $unary (func (param i32) (result i32)))
  (table 4 funcref)
  (elem (i32.const 0) $thrower $quiet $thrower-n)

  (func $thrower (param i32) (result i32)
    (throw $e (local.get 0)))
  (func $quiet (param i32) (result i32)
    (i32.add (local.get 0) (i32.const 1)))
  (func $thrower-n (param i32) (result i32)
    (throw $n))
  (func $thrower-other (param i32) (result i32)
    (throw $other (local.get 0)))

  ;; A throw its own function catches.
  (func (export "local") (param i32) (result i32)
    (block $h (result i32)
      (try_table (catch $e $h)
        (throw $e (local.get 0)))
      (i32.const -1)))

  ;; A call's exception, and a call of none.
  (func (export "caught") (param i32) (result i32)
    (block $h (result i32)
      (try_table (catch $e $h)
        (drop (call $thrower (local.get 0))))
      (i32.const -1)))
  (func (export "returned") (param i32) (result i32)
    (block $h (result i32)
      (try_table (result i32) (catch $e $h)
        (call $quiet (local.get 0)))))

  ;; Nothing catches, or nothing of that tag.
  (func (export "uncaught") (param i32) (result i32)
    (call $thrower (local.get 0)))
  (func (export "uncaught-tag") (param i32) (result i32)
    (block $h
      (try_table (catch $n $h)
        (return (call $thrower (local.get 0)))))
    (i32.const -2))

  ;; The clauses in their order: the first of the exception's tag, or the
  ;; one of any tag.
  (func $tags (param $which i32) (param $x i32) (result i32)
    (block $any
      (block $h-n
        (block $h-e (result i32)
          (try_table (catch $e $h-e) (catch $n $h-n) (catch_all $any)
            (if (i32.eq (local.get $which) (i32.const 0))
              (then (drop (call $thrower (local.get $x)))))
            (if (i32.eq (local.get $which) (i32.const 1))
              (then (drop (call $thrower-n (local.get $x)))))
            (if (i32.eq (local.get $which) (i32.const 2))
              (then (drop (call $thrower-other (local.get $x)))))
            (return (i32.const 0)))
          (unreachable))
        (return (i32.add (i32.const 1000))))
      (return (i32.const 2000)))
    (i32.const 3000))
  (export "tags" (func $tags))

  ;; An exception of no clause of the try_table goes to the one around.
  (func (export "outer") (param $which i32) (param $x i32) (result i32)
    (block $h-other (result i32)
      (try_table (catch $other $h-other)
        (block $h-n
          (try_table (catch $n $h-n)
            (if (i32.eq (local.get $which) (i32.const 1))
              (then (drop (call $thrower-n (local.get $x)))))
            (drop (call $thrower-other (local.get $x))))
          (return (i32.const -1)))
        (return (i32.const 111)))
      (i32.const -2)))

  ;; The exception as a value: thrown again where it was caught, later, or
  ;; never; none is a trap.
  (func $rethrower (param i32) (result i32)
    (local $x exnref)
    (block $h (result exnref)
      (try_table (catch_all_ref $h)
        (drop (call $thrower (local.get 0))))
      (return (i32.const -1)))
    (local.set $x)
    (global.set $depth (i32.add (global.get $depth) (i32.const 1)))
    (throw_ref (local.get $x)))
  (func (export "again") (param i32) (result i32)
    (global.set $depth (i32.const 0))
    (block $h (result i32)
      (try_table (catch $e $h)
        (drop (call $rethrower (local.get 0))))
      (return (i32.const -1)))
    (i32.add (i32.mul (global.get $depth) (i32.const 1000))))
  (func (export "both") (param i32) (result i32)
    (local $x exnref)
    (block $h (result i32 exnref)
      (try_table (catch_ref $e $h)
        (drop (call $thrower (local.get 0))))
      (return (i32.const -1)))
    (local.set $x)
    (block $again (result i32)
      (try_table (catch $e $again)
        (throw_ref (local.get $x)))
      (unreachable))
    (i32.add))
  (func (export "none") (result i32)
    (local $x exnref)
    (throw_ref (local.get $x)))
  (func (export "is-none") (result i32)
    (local $x exnref)
    (i32.add (ref.is_null (local.get $x)) (ref.is_null (ref.null exn))))

  ;; Through the frames between: each has its own values in the registers
  ;; a function keeps and in its slots, and who catches finds its own.
  (func $middle (param $x i32) (param $levels i32) (result i32)
    (local $a i32) (local $b i32) (local $c i32) (local $d i32) (local $f i32) (local $g i32) (local $h i32)
    (local.set $a (i32.mul (local.get $x) (i32.const 3)))
    (local.set $b (i32.mul (local.get $x) (i32.const 5)))
    (local.set $c (i32.mul (local.get $x) (i32.const 7)))
    (local.set $d (i32.mul (local.get $x) (i32.const 11)))
    (local.set $f (i32.mul (local.get $x) (i32.const 13)))
    (local.set $g (i32.mul (local.get $x) (i32.const 17)))
    (local.set $h (i32.mul (local.get $x) (i32.const 19)))
    (if (i32.eqz (local.get $levels))
      (then (drop (call $thrower (local.get $x))))
      (else (drop (call $middle (i32.add (local.get $x) (i32.const 1)) (i32.sub (local.get $levels) (i32.const 1))))))
    (i32.add (local.get $a) (i32.add (local.get $b) (i32.add (local.get $c) (i32.add (local.get $d)
      (i32.add (local.get $f) (i32.add (local.get $g) (local.get $h))))))))
  (func (export "frames") (param $x i32) (param $levels i32) (result i32)
    (local $a i32) (local $b i32) (local $c i32) (local $d i32) (local $f i32) (local $g i32) (local $h i32) (local $got i32)
    (local.set $a (i32.add (local.get $x) (i32.const 100)))
    (local.set $b (i32.add (local.get $x) (i32.const 200)))
    (local.set $c (i32.add (local.get $x) (i32.const 300)))
    (local.set $d (i32.add (local.get $x) (i32.const 400)))
    (local.set $f (i32.add (local.get $x) (i32.const 500)))
    (local.set $g (i32.add (local.get $x) (i32.const 600)))
    (local.set $h (i32.add (local.get $x) (i32.const 700)))
    (block $done
      (local.set $got
        (block $caught (result i32)
          (try_table (catch $e $caught)
            (drop (call $middle (local.get $x) (local.get $levels))))
          (br $done))))
    (i32.add (local.get $got) (i32.add (local.get $a) (i32.add (local.get $b) (i32.add (local.get $c) (i32.add (local.get $d)
      (i32.add (local.get $f) (i32.add (local.get $g) (local.get $h)))))))))

  ;; A variable is what it was when the call was made, not what the code
  ;; after the call would make it.
  (func (export "variables") (param $x i32) (result i32)
    (local $v i32)
    (local.set $v (i32.const 1))
    (block $h (result i32)
      (try_table (catch $e $h)
        (local.set $v (i32.const 2))
        (drop (call $quiet (local.get $x)))
        (local.set $v (i32.const 3))
        (drop (call $thrower (local.get $x)))
        (local.set $v (i32.const 4)))
      (i32.const 0))
    (i32.add (i32.mul (local.get $v) (i32.const 100))))

  ;; The memory keeps what was written before the exception.
  (func $writer (param i32) (result i32)
    (i32.store (i32.const 64) (local.get 0))
    (throw $e (i32.const 5)))
  (func (export "written") (param i32) (result i32)
    (i32.store (i32.const 64) (i32.const 0))
    (block $h (result i32)
      (try_table (catch $e $h)
        (drop (call $writer (local.get 0))))
      (i32.const 0))
    (i32.add (i32.load (i32.const 64))))

  ;; A call through the table.
  (func (export "indirect") (param $which i32) (param $x i32) (result i32)
    (block $any
      (block $h (result i32)
        (try_table (catch $e $h) (catch_all $any)
          (return (call_indirect (type $unary) (local.get $x) (local.get $which))))
        (unreachable))
      (return (i32.add (i32.const 500))))
    (i32.const 900))

  ;; A loop that catches and goes on, and one an exception leaves.
  (func (export "loop") (param $n i32) (result i32)
    (local $i i32) (local $sum i32)
    (loop $next
      (block $h (result i32)
        (try_table (result i32) (catch $e $h)
          (if (i32.and (local.get $i) (i32.const 1))
            (then (drop (call $thrower (local.get $i))))
            (else (local.set $sum (i32.add (local.get $sum) (call $quiet (local.get $i))))))
          (i32.const 0)))
      (local.set $sum (i32.add (local.get $sum) (i32.mul (i32.const 2))))
      (br_if $next (i32.lt_u (local.tee $i (i32.add (local.get $i) (i32.const 1))) (local.get $n))))
    (local.get $sum))
  (func $counts (param $n i32) (result i32)
    (local $i i32)
    (loop $next
      (if (i32.eq (local.get $i) (local.get $n))
        (then (drop (call $thrower (local.get $i)))))
      (i32.store8 (i32.add (i32.const 128) (local.get $i)) (local.get $i))
      (local.set $i (i32.add (local.get $i) (i32.const 1)))
      (br $next))
    (unreachable))
  (func (export "left") (param $n i32) (result i32)
    (block $h (result i32)
      (try_table (catch $e $h)
        (drop (call $counts (local.get $n))))
      (i32.const -1))
    (i32.add (i32.load8_u (i32.add (i32.const 127) (local.get $n)))))

  ;; A function that catches below itself again and again.
  (func $down (param $n i32) (result i32)
    (if (i32.eqz (local.get $n))
      (then (throw $e (i32.const 1))))
    (block $h (result i32)
      (try_table (catch $e $h)
        (return (call $down (i32.sub (local.get $n) (i32.const 1)))))
      (unreachable))
    (local.set $n (i32.add (local.get $n)))
    (throw $e (local.get $n)))
  (func (export "down") (param $n i32) (result i32)
    (block $h (result i32)
      (try_table (catch $e $h)
        (return (call $down (local.get $n))))
      (unreachable)))

  ;; A clause whose label is the function's: what it passes is returned.
  (func (export "returns") (param i32) (result i32)
    (try_table (catch $e 0)
      (drop (call $thrower (local.get 0))))
    (i32.const -1))

  ;; Wide values around a call an exception leaves.
  (func (export "wide") (param $x i64) (param $y f64) (result f64)
    (local $z f64)
    (local.set $z (f64.mul (local.get $y) (f64.const 2)))
    (block $h (result i32)
      (try_table (catch $e $h)
        (drop (call $thrower (i32.wrap_i64 (local.get $x)))))
      (i32.const 0))
    (f64.add (f64.convert_i32_s) (f64.add (local.get $z) (f64.convert_i64_s (i64.shl (local.get $x) (i64.const 33))))))
)

(assert_return (invoke "local" (i32.const 7)) (i32.const 7))
(assert_return (invoke "caught" (i32.const 42)) (i32.const 42))
(assert_return (invoke "caught" (i32.const -1)) (i32.const -1))
(assert_return (invoke "returned" (i32.const 42)) (i32.const 43))
(assert_exception (invoke "uncaught" (i32.const 1)))
(assert_exception (invoke "uncaught-tag" (i32.const 1)))
(assert_return (invoke "caught" (i32.const 9)) (i32.const 9))

(assert_return (invoke "tags" (i32.const 0) (i32.const 5)) (i32.const 1005))
(assert_return (invoke "tags" (i32.const 1) (i32.const 5)) (i32.const 2000))
(assert_return (invoke "tags" (i32.const 2) (i32.const 5)) (i32.const 3000))
(assert_return (invoke "tags" (i32.const 3) (i32.const 5)) (i32.const 0))
(assert_return (invoke "outer" (i32.const 0) (i32.const 6)) (i32.const 6))
(assert_return (invoke "outer" (i32.const 1) (i32.const 6)) (i32.const 111))

(assert_return (invoke "again" (i32.const 3)) (i32.const 1003))
(assert_return (invoke "both" (i32.const 21)) (i32.const 42))
(assert_trap (invoke "none") "null exception reference")
(assert_return (invoke "is-none") (i32.const 2))

(assert_return (invoke "frames" (i32.const 1) (i32.const 0)) (i32.const 2808))
(assert_return (invoke "frames" (i32.const 1) (i32.const 1)) (i32.const 2809))
(assert_return (invoke "frames" (i32.const 2) (i32.const 40)) (i32.const 2856))
(assert_return (invoke "frames" (i32.const 3) (i32.const 3000)) (i32.const 5824))

(assert_return (invoke "variables" (i32.const 8)) (i32.const 308))
(assert_return (invoke "written" (i32.const 70)) (i32.const 75))
(assert_return (invoke "indirect" (i32.const 0) (i32.const 3)) (i32.const 503))
(assert_return (invoke "indirect" (i32.const 1) (i32.const 3)) (i32.const 4))
(assert_return (invoke "indirect" (i32.const 2) (i32.const 3)) (i32.const 900))
(assert_trap (invoke "indirect" (i32.const 3) (i32.const 3)) "uninitialized element")
(assert_return (invoke "loop" (i32.const 6)) (i32.const 165))
(assert_return (invoke "left" (i32.const 100)) (i32.const 199))
(assert_return (invoke "down" (i32.const 0)) (i32.const 1))
(assert_return (invoke "down" (i32.const 5)) (i32.const 16))
(assert_return (invoke "down" (i32.const 2000)) (i32.const 2001001))
(assert_return (invoke "returns" (i32.const 77)) (i32.const 77))
(assert_return (invoke "wide" (i64.const 3) (f64.const 1.5)) (f64.const 25769803782))

;; A module of no tag has try_tables too: blocks.
(module
  (func $one (result i32)
    (i32.const 1))
  (func (export "plain") (result i32)
    (block $any
      (return
        (try_table (result i32) (catch_all $any)
          (call $one))))
    (i32.const -1)))

(assert_return (invoke "plain") (i32.const 1))

;; What is no module of ours.
(assert_invalid
  (module (func (throw 0)))
  "unknown tag 0")
(assert_invalid
  (module (tag (param i32)) (func (try_table (catch 0 1))))
  "unknown label")
