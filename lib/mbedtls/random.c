/*
 * The random bytes of PSA's interface, MBEDTLS_PSA_CRYPTO_EXTERNAL_RNG's
 * (mbedtls_config.h): the kernel's cryptographic generator, getrandom's,
 * which never blocks. Mbed TLS keeps no generator of its own then.
 */
#include <psa/crypto.h>

#include <errno.h>
#include <sys/random.h>

psa_status_t mbedtls_psa_external_get_random(mbedtls_psa_external_random_context_t* context, uint8_t* output, size_t size, size_t* length) {
    (void)context;

    for (size_t got = 0; got < size;) {
        ssize_t n = getrandom(output + got, size - got, 0);

        if (n < 0) {
            if (errno == EINTR) {
                continue;
            }

            *length = 0;

            return PSA_ERROR_INSUFFICIENT_ENTROPY;
        }

        got += (size_t)n;
    }

    *length = size;

    return PSA_SUCCESS;
}
