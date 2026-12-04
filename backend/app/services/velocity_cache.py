import threading
import time
from collections import OrderedDict, deque
from typing import Dict, Optional

class SlidingWindowVelocityCache:
    """
    In-process sliding-window counters per card1 + addr1 key: transactions in the last
    10 minutes, spend in the last hour, and a z-score against the key's recent amounts.

    Limits: state lives in this process only (lost on restart, not shared between
    workers) and is bounded to MAX_KEYS keys and HISTORY_LEN amounts per key.
    """
    MAX_KEYS = 50_000
    HISTORY_LEN = 200

    def __init__(self, window_10m_sec: int = 600, window_1h_sec: int = 3600):
        self.window_10m_sec = window_10m_sec
        self.window_1h_sec = window_1h_sec
        # entity_key -> (deque of (timestamp, amount) in the last hour, deque of recent amounts)
        self._entries: "OrderedDict[str, tuple[deque, deque]]" = OrderedDict()
        self._lock = threading.Lock()

    def record_and_get_velocity(
        self,
        card1: Optional[int],
        addr1: Optional[float],
        amount: float,
        timestamp: Optional[float] = None
    ) -> Dict[str, float]:
        """Records a transaction and returns the sliding-window metrics for its key."""
        now = timestamp or time.time()
        card_key = str(card1 if card1 is not None else "anon_card")
        composite_key = f"{card_key}_{addr1 if addr1 is not None else 'anon_addr'}"

        with self._lock:
            entry = self._entries.get(composite_key)
            if entry is None:
                entry = (deque(), deque(maxlen=self.HISTORY_LEN))
                self._entries[composite_key] = entry
                if len(self._entries) > self.MAX_KEYS:
                    self._entries.popitem(last=False)  # evict the least recently used key
            else:
                self._entries.move_to_end(composite_key)
            queue, history = entry

            cutoff = now - self.window_1h_sec
            while queue and queue[0][0] < cutoff:
                queue.popleft()

            queue.append((now, amount))
            history.append(amount)

            cutoff_10m = now - self.window_10m_sec
            burst_10m_count = sum(1 for ts, _ in queue if ts >= cutoff_10m)
            sum_1h = sum(amt for _, amt in queue)

            if len(history) > 1:
                mean_amt = sum(history) / len(history)
                variance = sum((x - mean_amt) ** 2 for x in history) / len(history)
                std_amt = variance ** 0.5 or 1.0
                z_score = (amount - mean_amt) / std_amt
            else:
                mean_amt = amount
                z_score = 0.0

        return {
            "card_addr_10m_burst_count": float(burst_10m_count),
            "card_addr_1h_spending_sum": round(float(sum_1h), 2),
            "card_addr_historical_mean": round(float(mean_amt), 2),
            "spending_z_score": round(float(z_score), 3),
            "is_velocity_anomalous": bool(burst_10m_count >= 3 or z_score >= 3.0)
        }

    def clear(self):
        with self._lock:
            self._entries.clear()

velocity_cache = SlidingWindowVelocityCache()
