/* GC-backed UMA (Universal Memory Allocator) replacement for single-CPU
 * F-Stack under pizdos's moving/compacting GC.
 *
 * Instead of FreeBSD's slab/bucket/free-list caches (which pin pages and
 * fragment physical RAM permanently), every UMA object is allocated directly
 * as an individual KEPT_DYNAMIC GC object via ff_calloc(). On free, dtor /
 * zfini / fini run immediately and the reference is dropped so the compacting
 * GC reclaims and slides live objects back together with zero fragmentation. */

#include <sys/param.h>
#include <sys/systm.h>
#include <sys/malloc.h>
#include <sys/smr.h>
#include <vm/vm.h>
#include <vm/uma.h>

#include "ff_host_interface.h"

extern void smr_init(void);
extern void *ff_malloc_noptr(uint64_t size);
extern void *ff_malloc_noptr_uninit(uint64_t size);

static int
uma_is_noptr_name(const char *name)
{
	if (name == NULL)
		return (0);
	return (strcmp(name, "mbuf_cluster") == 0 ||
	    strcmp(name, "mbuf_jumbo_page") == 0 ||
	    strcmp(name, "mbuf_jumbo_9k") == 0 ||
	    strcmp(name, "mbuf_jumbo_16k") == 0 ||
	    strcmp(name, "mbuf_ext_refcnt") == 0);
}

static int
uma_cache_cap_for(const char *name)
{
	if (name == NULL)
		return (0);
	if (strcmp(name, "mbuf") == 0 ||
	    strcmp(name, "mbuf_packet") == 0 ||
	    strcmp(name, "mbuf_cluster") == 0 ||
	    strcmp(name, "mbuf_jumbo_page") == 0 ||
	    strcmp(name, "mbuf_ext_refcnt") == 0)
		return (512);
	if (strcmp(name, "mbuf_jumbo_16k") == 0)
		return (128);
	if (strcmp(name, "mbuf_jumbo_9k") == 0)
		return (64);
	return (0);
}

struct uma_zone {
	const char	*name;
	size_t		size;
	uma_ctor	ctor;
	uma_dtor	dtor;
	uma_init	init;
	uma_fini	fini;
	uma_init	zinit;
	uma_fini	zfini;
	uma_import	zimport;
	uma_release	zrelease;
	void		*arg;
	struct uma_zone	*primary;
	uint32_t	flags;
	int		noptr;
	void		**cache;
	int		cache_n;
	int		cache_max;
	struct uma_zone	*cache_next;
	smr_t		smr;
	int		max_items;
	int		cur_items;
	uma_maxaction_t	maxaction;
	const char	*warning;
};

static struct uma_zone *uma_cached_zones;

static void
uma_zone_enable_cache(struct uma_zone *z, const char *name)
{
	int cap;

	cap = uma_cache_cap_for(name);
	if (cap <= 0)
		return;
	z->cache = ff_calloc((uint64_t)cap, sizeof(void *));
	if (z->cache == NULL)
		return;
	z->cache_max = cap;
	z->cache_n = 0;
	z->cache_next = uma_cached_zones;
	uma_cached_zones = z;
}

static void
uma_zone_drain_one(struct uma_zone *zone)
{
	int i;
	void *item;

	if (zone == NULL || zone->cache == NULL)
		return;
	while (zone->cache_n > 0) {
		i = --zone->cache_n;
		item = zone->cache[i];
		zone->cache[i] = NULL;
		if (item == NULL)
			continue;
		if (zone->zfini != NULL)
			zone->zfini(item, (int)zone->size);
		if (zone->fini != NULL)
			zone->fini(item, (int)zone->size);
		if (zone->zrelease != NULL)
			zone->zrelease(zone->arg, &item, 1);
		else
			ff_free(item);
	}
}

void
uma_drain_caches(void)
{
	struct uma_zone *z;

	for (z = uma_cached_zones; z != NULL; z = z->cache_next) {
		if (z->cache_n > 0)
			uma_zone_drain_one(z);
	}
}

static unsigned int uma_cache_align_mask = 63;

unsigned int
uma_get_cache_align_mask(void)
{
	return (uma_cache_align_mask);
}

void
uma_set_cache_align_mask(unsigned int mask)
{
	uma_cache_align_mask = mask;
}

void
uma_startup1(vm_offset_t virtual_avail)
{
	(void)virtual_avail;
	smr_init();
}

void
uma_startup2(void)
{
}

uma_zone_t
uma_zcreate(const char *name, size_t size, uma_ctor ctor, uma_dtor dtor,
    uma_init uminit, uma_fini fini, int align, uint32_t flags)
{
	struct uma_zone *z;

	(void)align;
	z = ff_calloc(1, sizeof(*z));
	if (z == NULL)
		return (NULL);
	z->name = name;
	z->size = size;
	z->ctor = ctor;
	z->dtor = dtor;
	z->init = uminit;
	z->fini = fini;
	z->flags = flags;
	z->noptr = uma_is_noptr_name(name);
	uma_zone_enable_cache(z, name);
	if ((flags & UMA_ZONE_SMR) != 0)
		z->smr = smr_create(name, 0, 0);
	return (z);
}

uma_zone_t
uma_zsecond_create(const char *name, uma_ctor ctor, uma_dtor dtor,
    uma_init zinit, uma_fini zfini, uma_zone_t primary)
{
	struct uma_zone *z;

	z = ff_calloc(1, sizeof(*z));
	if (z == NULL)
		return (NULL);
	z->name = name;
	z->primary = primary;
	z->size = primary->size;
	z->init = primary->init;
	z->fini = primary->fini;
	z->zinit = zinit;
	z->zfini = zfini;
	z->ctor = ctor;
	z->dtor = dtor;
	z->flags = UMA_ZONE_SECONDARY;
	uma_zone_enable_cache(z, name);
	return (z);
}

uma_zone_t
uma_zcache_create(const char *name, int size, uma_ctor ctor, uma_dtor dtor,
    uma_init zinit, uma_fini zfini, uma_import zimport, uma_release zrelease,
    void *arg, int flags)
{
	struct uma_zone *z;

	z = ff_calloc(1, sizeof(*z));
	if (z == NULL)
		return (NULL);
	z->name = name;
	z->size = size > 0 ? (size_t)size : 0;
	z->ctor = ctor;
	z->dtor = dtor;
	z->zinit = zinit;
	z->zfini = zfini;
	z->zimport = zimport;
	z->zrelease = zrelease;
	z->arg = arg;
	z->flags = (uint32_t)flags;
	return (z);
}

void
uma_zdestroy(uma_zone_t zone)
{
	if (zone == NULL)
		return;
	uma_zone_drain_one(zone);
	if (zone->smr != NULL && (zone->flags & UMA_ZONE_SMR) != 0)
		smr_destroy(zone->smr);
	ff_free(zone);
}

static __attribute__((cold)) void
uma_zfree_slow(uma_zone_t zone, void *item)
{
	if (zone->zfini != NULL)
		zone->zfini(item, (int)zone->size);
	if (zone->fini != NULL)
		zone->fini(item, (int)zone->size);
	if (zone->zrelease != NULL)
		zone->zrelease(zone->arg, &item, 1);
	else
		ff_free(item);
}

static __attribute__((cold)) void *
uma_zalloc_slow(uma_zone_t zone, void *arg, int flags)
{
	void *item;
	size_t sz;

	if (zone->max_items > 0 && zone->cur_items >= zone->max_items) {
		if (zone->maxaction != NULL)
			zone->maxaction(zone, flags);
		if (zone->cur_items >= zone->max_items)
			return (NULL);
	}
	if (zone->zimport != NULL) {
		item = NULL;
		if (zone->zimport(zone->arg, &item, 1, 0, flags) < 1 || item == NULL)
			return (NULL);
	} else {
		sz = zone->size > 0 ? zone->size : 1;
		if (zone->noptr) {
			if ((flags & M_ZERO) != 0)
				item = ff_malloc_noptr(sz);
			else
				item = ff_malloc_noptr_uninit(sz);
		} else {
			item = ff_malloc(sz);
		}
		if (item == NULL)
			return (NULL);
	}
	if (zone->init != NULL && zone->init(item, (int)zone->size, flags) != 0) {
		if (zone->zrelease != NULL)
			zone->zrelease(zone->arg, &item, 1);
		else
			ff_free(item);
		return (NULL);
	}
	if (zone->zinit != NULL && zone->zinit(item, (int)zone->size, flags) != 0) {
		if (zone->fini != NULL)
			zone->fini(item, (int)zone->size);
		if (zone->zrelease != NULL)
			zone->zrelease(zone->arg, &item, 1);
		else
			ff_free(item);
		return (NULL);
	}
	if (zone->ctor != NULL && zone->ctor(item, (int)zone->size, arg, flags) != 0) {
		uma_zfree_slow(zone, item);
		return (NULL);
	}
	zone->cur_items++;
	return (item);
}

void *
uma_zalloc_arg(uma_zone_t zone, void *arg, int flags)
{
	void *item;

	if (zone == NULL)
		return (NULL);
	if (zone->cache_n > 0 && (flags & M_ZERO) == 0 &&
	    (zone->max_items <= 0 || zone->cur_items < zone->max_items)) {
		int idx = --zone->cache_n;

		item = zone->cache[idx];
		zone->cache[idx] = NULL;
		if (zone->ctor != NULL &&
		    zone->ctor(item, (int)zone->size, arg, flags) != 0) {
			uma_zfree_slow(zone, item);
			return (NULL);
		}
		zone->cur_items++;
		return (item);
	}
	return (uma_zalloc_slow(zone, arg, flags));
}

void *
uma_zalloc_pcpu_arg(uma_zone_t zone, void *arg, int flags)
{
	return (uma_zalloc_arg(zone, arg, flags));
}

void *
uma_zalloc_smr(uma_zone_t zone, int flags)
{
	return (uma_zalloc_arg(zone, NULL, flags));
}

void *
uma_zalloc_domain(uma_zone_t zone, void *arg, int domain, int flags)
{
	(void)domain;
	return (uma_zalloc_arg(zone, arg, flags));
}

void
uma_zfree_arg(uma_zone_t zone, void *item, void *arg)
{
	if (zone == NULL || item == NULL)
		return;
	if (zone->dtor != NULL)
		zone->dtor(item, (int)zone->size, arg);
	if (zone->cur_items > 0)
		zone->cur_items--;
	if (zone->cache_n < zone->cache_max) {
		zone->cache[zone->cache_n++] = item;
		return;
	}
	uma_zfree_slow(zone, item);
}

void
uma_zfree_pcpu_arg(uma_zone_t zone, void *item, void *arg)
{
	uma_zfree_arg(zone, item, arg);
}

void
uma_zfree_smr(uma_zone_t zone, void *item)
{
	uma_zfree_arg(zone, item, NULL);
}

void
uma_zwait(uma_zone_t zone)
{
	(void)zone;
}

void
uma_reclaim(int req)
{
	(void)req;
	uma_drain_caches();
}

void
uma_reclaim_domain(int req, int domain)
{
	(void)req;
	(void)domain;
	uma_drain_caches();
}

void
uma_zone_reclaim(uma_zone_t zone, int req)
{
	(void)req;
	uma_zone_drain_one(zone);
}

void
uma_zone_reclaim_domain(uma_zone_t zone, int req, int domain)
{
	(void)req;
	(void)domain;
	uma_zone_drain_one(zone);
}

void
uma_reclaim_wakeup(void)
{
}

void
uma_reclaim_worker(void *arg)
{
	(void)arg;
}

void
uma_zone_reserve(uma_zone_t zone, int nitems)
{
	(void)zone;
	(void)nitems;
}

int
uma_zone_reserve_kva(uma_zone_t zone, int nitems)
{
	(void)zone;
	(void)nitems;
	return (1);
}

int
uma_zone_set_max(uma_zone_t zone, int nitems)
{
	if (zone == NULL)
		return (0);
	zone->max_items = nitems;
	return (nitems);
}

void
uma_zone_set_maxcache(uma_zone_t zone, int nitems)
{
	(void)zone;
	(void)nitems;
}

int
uma_zone_get_max(uma_zone_t zone)
{
	return (zone != NULL ? zone->max_items : 0);
}

int
uma_zone_get_cur(uma_zone_t zone)
{
	return (zone != NULL ? zone->cur_items : 0);
}

void
uma_zone_set_warning(uma_zone_t zone, const char *warning)
{
	if (zone != NULL)
		zone->warning = warning;
}

void
uma_zone_set_maxaction(uma_zone_t zone, uma_maxaction_t fn)
{
	if (zone != NULL)
		zone->maxaction = fn;
}

void
uma_zone_set_init(uma_zone_t zone, uma_init uminit)
{
	if (zone != NULL)
		zone->init = uminit;
}

void
uma_zone_set_fini(uma_zone_t zone, uma_fini fini)
{
	if (zone != NULL)
		zone->fini = fini;
}

void
uma_zone_set_zinit(uma_zone_t zone, uma_init zinit)
{
	if (zone != NULL)
		zone->zinit = zinit;
}

void
uma_zone_set_zfini(uma_zone_t zone, uma_fini zfini)
{
	if (zone != NULL)
		zone->zfini = zfini;
}

void
uma_zone_set_allocf(uma_zone_t zone, uma_alloc allocf)
{
	(void)zone;
	(void)allocf;
}

void
uma_zone_set_freef(uma_zone_t zone, uma_free freef)
{
	(void)zone;
	(void)freef;
}

void
uma_zone_set_smr(uma_zone_t zone, smr_t smr)
{
	if (zone != NULL)
		zone->smr = smr;
}

smr_t
uma_zone_get_smr(uma_zone_t zone)
{
	return (zone != NULL ? zone->smr : NULL);
}

void
uma_prealloc(uma_zone_t zone, int itemcnt)
{
	(void)zone;
	(void)itemcnt;
}

int
uma_zone_exhausted(uma_zone_t zone)
{
	if (zone == NULL || zone->max_items <= 0)
		return (0);
	return (zone->cur_items >= zone->max_items);
}

size_t
uma_zone_memory(uma_zone_t zone)
{
	if (zone == NULL)
		return (0);
	return ((size_t)zone->cur_items * zone->size);
}

unsigned long
uma_limit(void)
{
	return (64ul << 20);
}

unsigned long
uma_size(void)
{
	return (0);
}

long
uma_avail(void)
{
	return (64l << 20);
}
