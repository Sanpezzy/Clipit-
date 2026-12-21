"""Keep one instance of each configured CLIPIT service running."""
import threading
import time


class Supervisor:
    def __init__(self, starters, interval=10):
        self.starters = starters
        self.interval = interval
        self.threads = {}
        self.starts = {}
        self.retry_at = {}
        self.lock = threading.Lock()
        self.last_check = None
        self.stop = threading.Event()

    def check(self):
        with self.lock:
            for name, start in self.starters.items():
                thread = self.threads.get(name)
                if thread and thread.is_alive():
                    continue
                if time.monotonic() < self.retry_at.get(name, 0):
                    continue
                self.starts[name] = self.starts.get(name, 0) + 1
                self.retry_at[name] = time.monotonic() + 30
                try:
                    self.threads[name] = start()
                except Exception as error:
                    print(f"{name} unavailable ({type(error).__name__}), retrying in 30s", flush=True)
            self.last_check = time.monotonic()

    def run(self):
        while not self.stop.wait(self.interval):
            self.check()

    def snapshot(self):
        with self.lock:
            return {
                "monitoring": self.last_check is not None and not self.stop.is_set()
                              and time.monotonic() - self.last_check < 3*self.interval,
                "workers": [dict(name=name, running=bool(self.threads.get(name) and self.threads[name].is_alive()),
                                 restarts=max(0, self.starts.get(name, 0)-1)) for name in self.starters],
            }


def launch(name, target, *args):
    thread = threading.Thread(name=name, target=target, args=args, daemon=True)
    thread.start()
    return thread
