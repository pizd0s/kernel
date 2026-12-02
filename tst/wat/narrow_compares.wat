(module
  (type $case (func (param i32) (result i32)))
  (memory 1)
  (global (export "__stack_pointer") (mut i32) (i32.const 32768))
  ;; VALUES
  ;; BEGIN_FUNCTION
  ;; A condition of a load of the value at p: the branch on it, a select on
  ;; it, and its value, each of a load of its own, which is the condition's
  ;; operand alone.
  (func $case (type $case) (param $p i32) (result i32)
    (local $r i32)
    (if ;; BRANCH
      (then (local.set $r (i32.const 1))))
    (local.set $r (i32.or (local.get $r) (select (i32.const 2) (i32.const 0) ;; SELECT
    )))
    (i32.or (local.get $r) (i32.shl ;; VALUE
      (i32.const 2))))
  ;; END_FUNCTION
  ;; The hash of a case's results over the values, one at each eight bytes
  ;; from 4096.
  (func $hash (param $case i32) (param $count i32) (result i32)
    (local $p i32)
    (local $h i32)
    (loop $next
      (local.set $h (i32.add (i32.mul (local.get $h) (i32.const 31))
                             (call_indirect (type $case) (local.get $p) (local.get $case))))
      (local.set $p (i32.add (local.get $p) (i32.const 8)))
      (br_if $next (i32.lt_u (local.get $p) (i32.mul (local.get $count) (i32.const 8)))))
    (local.get $h))
)
