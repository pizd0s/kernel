#pragma once

/*
 * C23's checked integer arithmetic: each puts in *r the result of a and b,
 * wrapped to r's type, and is true when that is not the exact one. The
 * compiler's, as clang's own header has them.
 */
#define __STDC_VERSION_STDCKDINT_H__ 202311L

#define ckd_add(r, a, b) __builtin_add_overflow((a), (b), (r))
#define ckd_sub(r, a, b) __builtin_sub_overflow((a), (b), (r))
#define ckd_mul(r, a, b) __builtin_mul_overflow((a), (b), (r))
