"""
scheduler.py
-------------
The heap (priority queue) engine.

Design:
    - `database.py` is the source of truth (persisted to SQLite).
    - This module keeps an in-memory binary heap (via `heapq`, a
      min-heap) storing (-priority, seq, job_id) tuples, so negating
      the priority turns it into a max-heap: the highest priority job
      is always at index 0.
    - `job_priority` maps job_id -> its *current* priority. A heap
      entry is only valid if its encoded priority still matches this
      dict. This is the classic "lazy deletion" pattern: changing a
      job's priority doesn't hunt through the heap array (O(n)) — it
      just updates the dict and pushes a fresh entry (O(log n)).
      The old, now-stale entry is silently discarded the next time it
      would otherwise surface at the top of the heap.
    - Listing "all waiting jobs, sorted" is served straight from the
      database (already indexed by priority/seq), which is simpler
      and just as fast as sorting the heap's contents by hand.
"""

import heapq
import itertools

import database


class SchedulerError(Exception):
    pass


class JobScheduler:
    def __init__(self):
        self._heap = []            # list of (-priority, seq, job_id)
        self._job_priority = {}    # job_id -> current priority (present => waiting)
        self._counter = itertools.count()
        self._load_from_db()

    # ------------------------------------------------------------------
    def _load_from_db(self):
        """Rebuild in-memory heap state from persisted waiting jobs."""
        self._counter = itertools.count(database.max_seq() + 1)
        for row in database.get_waiting_jobs():
            self._job_priority[row["id"]] = row["priority"]
            heapq.heappush(self._heap, (-row["priority"], row["seq"], row["id"]))

    # ------------------------------------------------------------------
    def add_job(self, name: str, priority: int) -> dict:
        if not name or not name.strip():
            raise SchedulerError("Job name cannot be empty.")
        if not isinstance(priority, int) or not (1 <= priority <= 10):
            raise SchedulerError("Priority must be an integer between 1 and 10.")

        seq = next(self._counter)
        row = database.insert_job(name.strip(), priority, seq)
        self._job_priority[row["id"]] = priority
        heapq.heappush(self._heap, (-priority, seq, row["id"]))
        return dict(row)

    def process_next_job(self) -> dict:
        """Pop and return the highest priority waiting job."""
        while self._heap:
            neg_priority, seq, job_id = heapq.heappop(self._heap)
            current = self._job_priority.get(job_id)
            if current is not None and current == -neg_priority:
                # Entry is live: this is really the job's current priority.
                del self._job_priority[job_id]
                database.mark_processed(job_id)
                return dict(database.get_job(job_id))
            # else: stale entry (superseded by a priority change, or the
            # job was already processed) — discard and keep looking.
        raise SchedulerError("No waiting jobs to process.")

    def peek_next_job(self) -> dict:
        while self._heap and self._job_priority.get(self._heap[0][2]) != -self._heap[0][0]:
            heapq.heappop(self._heap)  # clean stale entries as we go
        if not self._heap:
            raise SchedulerError("No waiting jobs.")
        job_id = self._heap[0][2]
        return dict(database.get_job(job_id))

    def modify_priority(self, job_id: int, new_priority: int) -> dict:
        if not isinstance(new_priority, int) or not (1 <= new_priority <= 10):
            raise SchedulerError("Priority must be an integer between 1 and 10.")
        if job_id not in self._job_priority:
            raise SchedulerError(f"No waiting job with id {job_id}.")

        database.update_priority(job_id, new_priority)
        self._job_priority[job_id] = new_priority
        seq = next(self._counter)
        heapq.heappush(self._heap, (-new_priority, seq, job_id))
        return dict(database.get_job(job_id))

    def waiting_jobs(self) -> list:
        return [dict(row) for row in database.get_waiting_jobs()]

    def history(self, limit: int = 50) -> list:
        return [dict(row) for row in database.get_processed_jobs(limit)]

    def __len__(self):
        return len(self._job_priority)
