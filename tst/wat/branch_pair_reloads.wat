(module
  (type $unary (func (param i32) (result i32)))
  (table 2 funcref)
  (elem (i32.const 0) $kind $release)
  (global $tag (mut i32) (i32.const 0))
  (global $sink (mut i32) (i32.const 0))
  (global $released (mut i32) (i32.const 0))
  (func $kind (param $seed i32) (result i32)
    (i32.add (local.get $seed) (i32.const 7)))
  (func $release (param $x i32) (result i32)
    (global.set $released (local.get $x))
    (local.get $x))
  ;; BEGIN_FUNCTION
  (func $classify (param $syntax i32) (param $seed i32) (param $callee i32) ;; PARAMETERS
                  (result i32)
    (local $kind i32)
    ;; Two calls, and the values read just after them keep the registers
    ;; a call leaves: of the syntax and the kind one waits in the frame
    ;; for its next use. That is the second comparison when it compares
    ;; that one, which the first jump goes past. Both arms read both.
    (local.set $kind (call_indirect (type $unary) (local.get $seed) (local.get $callee)))
    (drop (call_indirect (type $unary) (local.get $seed) (i32.add (local.get $callee) (i32.const 1))))
    (global.set $sink ;; BUSY
    )
    (if (;; BOOLEAN
          ;; COMPARISONS
          )
      (then (global.set $tag (i32.add (i32.add (local.get $kind) (i32.const 123)) (i32.shl (local.get $syntax) (i32.const 8)))))
      (else (global.set $tag (i32.xor (i32.xor (local.get $kind) (i32.const 45)) (i32.shl (local.get $syntax) (i32.const 4))))))
    ;; RESULT
  )
  ;; END_FUNCTION
)
