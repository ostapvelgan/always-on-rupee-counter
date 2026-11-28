/* (hhs runtime) Always-On Rupee Counter, HSML edition: the runtime form of the native guard site "settled-close".
   hhs_rupee.c (the gameplay code, both hooks H1/H2) is unchanged.

   The native guard (nx2/hhs_sites/rupee.json): in f_833e3b10 (main+0x33C3B10), before its call at main+0x33C3B88 of
   f_802edef0 (main+0x2CDEF0), `if (hhs_rupee_defer_close(c)) goto L_833e3ba4;`. Lifted code there (Hookshot 3.0.2's lift
   with the native patch; the patcher inserts only that `if`):

       if (hhs_rupee_defer_close(c)) goto L_833e3ba4;        x0 = x19, x1 = 0; [x19+352] == 1 and [x19+353] == 1 here
       c->x[30] = 0x833e3b8c; f_802edef0(c);                 the settled close
       x0 = x19; x8 = 0; [x19+352] = 0;                      then L_833e3ba0: [x0+353] = x8 (0)
     L_833e3ba4: epilogue (x19, x20, x29, x30 from the stack), return

   So the guard skips three things: the call, and the two byte stores. Here:
     - the call: a hook on the callee f_802edef0 for the call whose x30 is 0x833e3b8c (hhs_rupee_rt_close_call): when
       the host defers, the call is not made;
     - the two stores: a hook on f_833e3b10 itself (hhs_rupee_rt_close_fn, entry-replace) runs the function and, when
       the close was deferred during it, puts both bytes back to what they were at the guard (1 and 1).
   What differs from native: x8 at the return (the native path leaves [x19+344]'s byte, here 0; x8 is a scratch register
   the caller does not read), and between the two stores and the function's return the bytes read 0 for a moment on this
   thread (nothing in the epilogue reads them). Both hooks are HSML function-entry hooks; the shape is checked offline
   (requires.call_sites: one direct call f_833e3b10 -> f_802edef0). */
#include "hhs_rt.h"
#include "hhs.h"

int hhs_rupee_defer_close(Ctx *c);
void f_833e3b10(Ctx *c);   /* (generated stubs: a64_lookup gives this mod's originals) */
void f_802edef0(Ctx *c);

typedef struct Deferred { int fired; uint64_t part; uint8_t b352, b353; } Deferred;
static _Thread_local Deferred here;

void hhs_rupee_rt_close_call(Ctx *c) {   /* the call at main+0x33C3B88 */
    if (hhs_rupee_defer_close(c)) {
        here.fired = 1;
        here.part = c->x[19];
        here.b352 = hhs_u8(here.part + 352);
        here.b353 = hhs_u8(here.part + 353);
        return;   /* the native guard's goto: no call */
    }
    f_802edef0(c);
}

int hhs_rupee_rt_close_fn(Ctx *c) {   /* f_833e3b10 itself */
    const Deferred outer = here;   /* (a nested call keeps the outer one's record) */
    here.fired = 0;
    f_833e3b10(c);
    if (here.fired) {   /* the stores the native goto skipped: undone */
        hhs_store8(here.part + 352, here.b352);
        hhs_store8(here.part + 353, here.b353);
    }
    here = outer;
    return 1;   /* (done: the generated detour returns without calling the function again) */
}
