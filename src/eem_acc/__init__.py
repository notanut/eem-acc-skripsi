"""EEM-ACC: self-reflective agentic AI with adaptive concurrency control."""

__version__ = "0.1.0"

import sys as _sys

if _sys.platform == "win32":
    # asyncio fires timers up to one clock tick early. Windows' tick is 15.6 ms (Linux: 1 ns), so simulated events would
    # fire too early. The simulator's clock is exact, so it gets Linux's tick. Done here because env/vtime.py is frozen,
    # and without importing it, because that would load NumPy too early.
    import asyncio as _asyncio

    _init = _asyncio.SelectorEventLoop.__init__

    def _init_with_linux_tick(self, *args, _init=_init, **kw) -> None:      # bound here: safe if this module is reloaded
        _init(self, *args, **kw)
        if type(self).__module__ == "eem_acc.env.vtime":
            self._clock_resolution = 1e-9

    _asyncio.SelectorEventLoop.__init__ = _init_with_linux_tick
