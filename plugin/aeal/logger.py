"""
AEAL - Event Logger

Append-only JSONL logging for execution events.
"""
import os
import json
import time
import hashlib
import secrets
from pathlib import Path
from typing import List, Optional
from datetime import datetime

from aeal.types import ExecutionEvent, EventType, AEALConfig


class EventLogger:
    """
    Append-only event logger.
    
    Writes events to JSONL files with privacy-preserving transformations.
    """
    
    def __init__(self, config: AEALConfig):
        self.config = config
        self.log_dir = Path(config.log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        self._counter = 0
        self._window_salt = secrets.token_hex(16)
        self._current_log_file: Optional[Path] = None
        self._window_start: Optional[int] = None
        
    def _get_log_file(self) -> Path:
        """Get current log file path."""
        if self._current_log_file is None:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            self._current_log_file = self.log_dir / f"events_{timestamp}.jsonl"
        return self._current_log_file
    
    def _bucket_timestamp(self, ts_ms: int) -> int:
        """Bucket timestamp for privacy."""
        return ExecutionEvent.bucket_timestamp(
            ts_ms, 
            self.config.timestamp_bucket_seconds
        )
    
    def _hash_ref(self, ref: str) -> str:
        """Hash reference ID with window salt for privacy."""
        if not self.config.hash_refs:
            return ref
        salted = f"{self._window_salt}:{ref}"
        return hashlib.sha256(salted.encode()).hexdigest()[:16]
    
    def log_event(
        self,
        event_type: EventType,
        name: str,
        ok: bool,
        ref: Optional[str] = None,
    ) -> ExecutionEvent:
        """
        Log an execution event.
        
        Args:
            event_type: Type of event (tool, task, pay, hb)
            name: Tool/task name
            ok: Success or failure
            ref: Optional reference ID (will be hashed)
            
        Returns:
            The logged event
        """
        self._counter += 1
        
        # Get current time and bucket it
        ts_ms = int(time.time() * 1000)
        bucketed_ts = self._bucket_timestamp(ts_ms)
        
        # Track window start
        if self._window_start is None:
            self._window_start = int(time.time())
        
        # Hash ref if present
        hashed_ref = self._hash_ref(ref) if ref else None
        
        # Create event
        event = ExecutionEvent(
            t=bucketed_ts,
            type=event_type,
            name=name,
            ok=ok,
            n=self._counter,
            ref=hashed_ref,
        )
        
        # Append to log file
        log_file = self._get_log_file()
        with open(log_file, "a") as f:
            f.write(json.dumps(event.to_dict()) + "\n")
        
        return event
    
    def log_tool(self, name: str, ok: bool, ref: Optional[str] = None) -> ExecutionEvent:
        """Log a tool execution event."""
        return self.log_event(EventType.TOOL, name, ok, ref)
    
    def log_task(self, name: str, ok: bool, ref: Optional[str] = None) -> ExecutionEvent:
        """Log a task execution event."""
        return self.log_event(EventType.TASK, name, ok, ref)
    
    def log_payment(self, name: str, ok: bool, ref: Optional[str] = None) -> ExecutionEvent:
        """Log a payment event."""
        return self.log_event(EventType.PAYMENT, name, ok, ref)
    
    def log_heartbeat(self, ok: bool = True) -> ExecutionEvent:
        """Log a heartbeat event."""
        return self.log_event(EventType.HEARTBEAT, "heartbeat", ok)
    
    def get_events(self, log_file: Optional[Path] = None) -> List[ExecutionEvent]:
        """
        Read all events from a log file.
        
        Args:
            log_file: Path to log file (uses current if not specified)
            
        Returns:
            List of events
        """
        file_path = log_file or self._current_log_file
        if file_path is None or not file_path.exists():
            return []
        
        events = []
        with open(file_path, "r") as f:
            for line in f:
                line = line.strip()
                if line:
                    events.append(ExecutionEvent.from_dict(json.loads(line)))
        return events
    
    def get_event_count(self) -> int:
        """Get current event count in this window."""
        return self._counter
    
    def get_window_start(self) -> Optional[int]:
        """Get window start timestamp."""
        return self._window_start
    
    def get_window_salt(self) -> str:
        """Get current window salt."""
        return self._window_salt
    
    def rotate_window(self) -> tuple[Path, str, int]:
        """
        Rotate to a new window.
        
        Returns:
            Tuple of (old_log_file, old_salt, old_window_start)
        """
        old_file = self._current_log_file
        old_salt = self._window_salt
        old_start = self._window_start
        
        # Reset for new window
        self._current_log_file = None
        self._window_salt = secrets.token_hex(16)
        self._window_start = None
        # Note: counter continues (monotonic across windows)
        
        return old_file, old_salt, old_start
    
    def should_commit(self) -> bool:
        """
        Check if we should commit based on cadence rules.
        
        Returns True if:
        - Event count >= max_events_per_window, OR
        - Time since window start >= commit_interval_seconds
        """
        if self._window_start is None:
            return False
        
        # Check event count
        if self._counter >= self.config.max_events_per_window:
            return True
        
        # Check time
        elapsed = int(time.time()) - self._window_start
        if elapsed >= self.config.commit_interval_seconds:
            return True
        
        return False

