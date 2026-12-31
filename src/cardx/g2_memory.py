"""Host-wide deltas for one worker lifetime. WSL memory is not a second pool."""
from threading import Event, Thread
from time import monotonic_ns

from cardx.resources import BudgetExceeded, memory_bytes


class HostWindow:
    def __init__(self, read=memory_bytes):
        self.read = read
        self.stop = Event()
        self.error = None
        self.rows = []
        self.thread = Thread(target=self._poll, daemon=True)

    def sample(self):
        available = self.read()[0]
        if type(available) is not int or available <= 0:
            raise BudgetExceeded("Missing available host RAM")
        self.rows.append((monotonic_ns(), available))

    def _poll(self):
        try:
            while not self.stop.wait(.2):
                self.sample()
        except Exception as exc:
            self.error = exc

    def __enter__(self):
        self.sample()
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join()
        self.sample()
        if self.error:
            raise self.error

    def report(self):
        if self.error:
            raise self.error
        rows = tuple(self.rows)
        start, baseline = rows[0]
        end, last = rows[-1]
        low = min(v for _, v in rows)
        return dict(samples=len(rows), elapsed_ns=end-start, baseline=baseline,
                    minimum=low, last=last, peak_increment=baseline-low,
                    resident_increment=max(0, baseline-last))


def remaining_bytes(reference, measured_increment):
    """Reserve only the unobserved part during a live launch, never credit a rebound."""
    if type(reference) is not int or reference <= 0 or type(measured_increment) is not int or measured_increment < 0:
        raise BudgetExceeded("Invalid incremental capacity observation")
    return max(0, reference-measured_increment)
