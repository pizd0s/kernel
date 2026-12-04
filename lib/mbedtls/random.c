/*
 * The random bytes of Mbed TLS (mbedtls_config.h): the kernel's
 * cryptographic generator, getrandom's, which never blocks. PSA's, of
 * MBEDTLS_PSA_CRYPTO_EXTERNAL_RNG, for which PSA keeps no generator of its
 * own, and the entropy of mbedtls_entropy_func, of
 * MBEDTLS_ENTROPY_HARDWARE_ALT, its one source, which a generator of a
 * program's is seeded with.
 */
#include <psa/crypto.h>
#include <mbedtls/entropy.h>

#include <errno.h>
#include <sys/random.h>

// size bytes of getrandom's into output: 0, or -1 of an error but EINTR.
static int fill(unsigned char* output, size_t size) {
    for (size_t got = 0; got < size;) {
        ssize_t n = getrandom(output + got, size - got, 0);

        if (n < 0) {
            if (errno == EINTR) {
                continue;
            }

            return -1;
        }

        got += (size_t)n;
    }

    return 0;
}

psa_status_t mbedtls_psa_external_get_random(mbedtls_psa_external_random_context_t* context, uint8_t* output, size_t size, size_t* length) {
    (void)context;

    if (fill(output, size) != 0) {
        *length = 0;

        return PSA_ERROR_INSUFFICIENT_ENTROPY;
    }

    *length = size;

    return PSA_SUCCESS;
}

int mbedtls_hardware_poll(void* data, unsigned char* output, size_t size, size_t* length) {
    (void)data;

    if (fill(output, size) != 0) {
        *length = 0;

        return MBEDTLS_ERR_ENTROPY_SOURCE_FAILED;
    }

    *length = size;

    return 0;
}
