/* What the stack's objects of FreeBSD's kernel name and nothing of it
 * has here: no kernel map of a machine's, whose end subr_param asks; no
 * AIO, whose queue a socket's job never reaches; the dynamic section of
 * the kernel's ELF file, which link_elf reads, empty; strdup(9), asprintf(9),
 * snprintf(9), ff_log and panic backed by kvprintf (keeping all variadic
 * formatting on GC-safe C va_list inside FreeBSD); plus small ABI wrappers
 * for the Shiton service layer. */
#include <sys/param.h>
#include <sys/systm.h>
#include <sys/aio.h>
#include <sys/event.h>
#include <sys/malloc.h>
#include <sys/libkern.h>
#include <sys/time.h>
#include <machine/stdarg.h>
#include <vm/vm.h>

#include "ff_config.h"
#include "ff_veth.h"

extern int ff_freebsd_init(void);
extern int ff_ioctl(int fd, unsigned long request, ...);
extern int ff_kevent(int kq, const struct kevent *changelist, int nchanges,
    struct kevent *eventlist, int nevents, const struct timespec *timeout);

extern void inet_log_line(uint32_t level, const char *buf, uint32_t len);
extern void inet_panic_line(const char *buf, uint32_t len);

struct ff_config ff_global_cfg;

vm_offset_t vm_max_kernel_address = ~(vm_offset_t)0;

struct _dynamic {
	long d_tag;
	long d_val;
} _DYNAMIC;

void
aio_cancel(struct kaiocb *job)
{
	(void)job;
}

struct bsd_sn_arg {
	char *str;
	size_t remain;
};

static void
bsd_sn_func(int ch, void *arg)
{
	struct bsd_sn_arg *a = arg;

	if (a->remain >= 2) {
		*a->str++ = (char)ch;
		a->remain--;
	}
}

int
vsnprintf(char *str, size_t size, const char *format, va_list ap)
{
	struct bsd_sn_arg info;
	int retval;

	info.str = str;
	info.remain = str != NULL ? size : 0;
	retval = kvprintf(format, bsd_sn_func, &info, 10, ap);
	if (str != NULL && size > 0)
		*info.str = '\0';
	return (retval);
}

int
snprintf(char *str, size_t size, const char *format, ...)
{
	va_list ap;
	int retval;

	va_start(ap, format);
	retval = vsnprintf(str, size, format, ap);
	va_end(ap);
	return (retval);
}

int
sprintf(char *str, const char *format, ...)
{
	va_list ap;
	int retval;

	va_start(ap, format);
	retval = vsnprintf(str, 0x7fffffff, format, ap);
	va_end(ap);
	return (retval);
}

int
ff_log(uint32_t level, uint32_t logtype, const char *format, ...)
{
	char buf[512];
	va_list ap;
	int n;

	(void)logtype;
	va_start(ap, format);
	n = vsnprintf(buf, sizeof(buf), format, ap);
	va_end(ap);
	if (n > 0) {
		uint32_t len = (uint32_t)n < sizeof(buf) - 1
		    ? (uint32_t)n : (uint32_t)(sizeof(buf) - 1);
		inet_log_line(level, buf, len);
	}
	return (n);
}

void
panic(const char *format, ...)
{
	char buf[512];
	va_list ap;
	int n;

	va_start(ap, format);
	n = vsnprintf(buf, sizeof(buf), format, ap);
	va_end(ap);
	if (n < 0)
		n = 0;
	inet_panic_line(buf, (uint32_t)n < sizeof(buf) - 1
	    ? (uint32_t)n : (uint32_t)(sizeof(buf) - 1));
	for (;;)
		;
}

char *
strdup(const char *string, struct malloc_type *type)
{
	size_t length = strlen(string) + 1;
	char *copy = malloc(length, type, M_WAITOK);

	memcpy(copy, string, length);
	return (copy);
}

int
vasprintf(char **ret, struct malloc_type *type, const char *format, va_list ap)
{
	va_list again;
	int length;

	va_copy(again, ap);
	length = vsnprintf(NULL, 0, format, again);
	va_end(again);
	*ret = malloc(length + 1, type, M_NOWAIT);
	if (*ret == NULL)
		return (-1);
	vsnprintf(*ret, length + 1, format, ap);
	return (length);
}

int
asprintf(char **ret, struct malloc_type *type, const char *format, ...)
{
	va_list ap;
	int length;

	va_start(ap, format);
	length = vasprintf(ret, type, format, ap);
	va_end(ap);
	return (length);
}

/* Thin ABI wrappers called by the Shiton service layer. */

int
inet_boot_stack(int hz, unsigned long physmem_bytes)
{
	ff_global_cfg.freebsd.hz = hz;
	ff_global_cfg.freebsd.physmem = physmem_bytes;
	return (ff_freebsd_init());
}

static struct ff_port_cfg inet_port_cfg;
static char inet_port_name[64];
static char inet_port_addr[32];
static char inet_port_mask[32];
static char inet_port_bcast[32];
static char inet_port_gw[32];

int
inet_attach_card(const char *name, const uint8_t *mac, const char *addr,
    const char *netmask, const char *broadcast, const char *gateway,
    uint16_t mtu)
{
	bzero(&inet_port_cfg, sizeof(inet_port_cfg));
	strlcpy(inet_port_name, name, sizeof(inet_port_name));
	strlcpy(inet_port_addr, addr, sizeof(inet_port_addr));
	strlcpy(inet_port_mask, netmask, sizeof(inet_port_mask));
	strlcpy(inet_port_bcast, broadcast, sizeof(inet_port_bcast));
	strlcpy(inet_port_gw, gateway, sizeof(inet_port_gw));
	inet_port_cfg.name = inet_port_name;
	inet_port_cfg.ifname = inet_port_name;
	memcpy(inet_port_cfg.mac, mac, 6);
	inet_port_cfg.addr = inet_port_addr;
	inet_port_cfg.netmask = inet_port_mask;
	inet_port_cfg.broadcast = inet_port_bcast;
	inet_port_cfg.gateway = inet_port_gw;
	inet_port_cfg.mtu = mtu;
	return (ff_veth_attach(&inet_port_cfg) != NULL ? 0 : -1);
}

int
inet_set_nonblock(int fd)
{
	int on = 1;

	/* LINUX_FIONBIO = 0x5421 (ff_ioctl translates Linux ioctls). */
	return (ff_ioctl(fd, 0x5421ul, &on));
}

int
inet_kq_watch(int kq, int fd, uint32_t id)
{
	static struct kevent change[2];

	bzero(change, sizeof(change));
	EV_SET(&change[0], (uintptr_t)fd, EVFILT_READ, EV_ADD, 0, 0,
	    (void *)(uintptr_t)id);
	EV_SET(&change[1], (uintptr_t)fd, EVFILT_WRITE, EV_ADD, 0, 0,
	    (void *)(uintptr_t)id);
	return (ff_kevent(kq, change, 2, NULL, 0, NULL));
}

int
inet_kq_poll(int kq, uint32_t *ids, int16_t *filters, uint16_t *flags, int max)
{
	static struct kevent events[64];
	struct timespec zero;
	int lim, n, i;

	lim = max < 64 ? max : 64;
	zero.tv_sec = 0;
	zero.tv_nsec = 0;
	n = ff_kevent(kq, NULL, 0, events, lim, &zero);
	for (i = 0; i < n; i++) {
		ids[i] = (uint32_t)(uintptr_t)events[i].udata;
		filters[i] = events[i].filter;
		flags[i] = events[i].flags;
	}
	return (n);
}

struct ff_dpdk_if_context {
	void *sc;
	void *ifp;
	uint16_t mtu;
};

struct ff_dpdk_if_context *
inet_ctx_alloc(void *sc, void *ifp, struct ff_port_cfg *cfg)
{
	struct ff_dpdk_if_context *ctx;

	ctx = malloc(sizeof(*ctx), M_DEVBUF, M_NOWAIT | M_ZERO);
	if (ctx == NULL)
		return (NULL);
	ctx->sc = sc;
	ctx->ifp = ifp;
	ctx->mtu = cfg->mtu;
	return (ctx);
}

void *
inet_ctx_ifp(struct ff_dpdk_if_context *ctx)
{
	return (ctx != NULL ? ctx->ifp : NULL);
}

uint16_t
inet_ctx_get_mtu(struct ff_dpdk_if_context *ctx)
{
	return (ctx != NULL ? ctx->mtu : 0);
}

void
inet_ctx_set_mtu(struct ff_dpdk_if_context *ctx, uint16_t mtu)
{
	if (ctx != NULL)
		ctx->mtu = mtu;
}
