#pragma once

#include <bin/inet/dhcp.h>

#include <stdint.h>

// The stack of a card: FreeBSD's, as F-Stack runs it, its interface name
// the card's, of the lease's address, mask and router; stackLoopback's
// has no card, its loopback interface the one, 127.0.0.1/8, as F-Stack
// sets it. Its clock ticks
// hz a second only as something is due: stackClock reads the clock and
// runs the ticks that went by, before anything asks the stack, so that
// what it does is of the time it is, and stackNow is that time, in
// microseconds; stackFrames gives it the frames the card has;
// stackTicks runs what is due and is how long until the first callout,
// in milliseconds, -1 for none, by the time of the events before it when
// there were any. stackLease gives the interface the
// lease's address, mask and router in place of those it had, none for
// an address 0: 0, or the errno.
void stackStart(int card, const char* name, const uint8_t* mac, const Lease& lease);
void stackLoopback();
int stackLease(const Lease& had, const Lease& lease);
void stackClock();
long long stackNow();
void stackFrames();
int stackTicks();
