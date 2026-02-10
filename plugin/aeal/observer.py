"""
AEAL - Execution Observer

Hooks into OpenClaw agent execution to observe and log events.
"""
import functools
import time
from typing import Callable, Optional, Any
from contextlib import contextmanager

from aeal.types import AEALConfig, EventType
from aeal.committer import CommitmentEngine


class ExecutionObserver:
    """
    Observes agent execution and logs events to AEAL.
    
    Can be used as:
    1. Decorator for tool/task functions
    2. Context manager for code blocks
    3. Direct API calls
    
    Example:
        observer = ExecutionObserver(config)
        
        # As decorator
        @observer.observe_tool("browser.act")
        def browser_act(url):
            ...
        
        # As context manager
        with observer.task("process_data"):
            ...
        
        # Direct API
        observer.log_tool("web_fetch", ok=True)
    """
    
    def __init__(self, config: AEALConfig):
        self.config = config
        self.engine = CommitmentEngine(config)
        self._enabled = True
    
    def enable(self):
        """Enable observation."""
        self._enabled = True
    
    def disable(self):
        """Disable observation (events won't be logged)."""
        self._enabled = False
    
    @property
    def is_enabled(self) -> bool:
        return self._enabled
    
    # ============ Direct Logging API ============
    
    def log_tool(self, name: str, ok: bool, ref: Optional[str] = None):
        """Log a tool execution event."""
        if self._enabled:
            self.engine.log_tool(name, ok, ref)
    
    def log_task(self, name: str, ok: bool, ref: Optional[str] = None):
        """Log a task execution event."""
        if self._enabled:
            self.engine.log_task(name, ok, ref)
    
    def log_payment(self, name: str, ok: bool, ref: Optional[str] = None):
        """Log a payment event."""
        if self._enabled:
            self.engine.log_payment(name, ok, ref)
    
    def log_heartbeat(self, ok: bool = True):
        """Log a heartbeat event."""
        if self._enabled:
            self.engine.log_heartbeat(ok)
    
    # ============ Decorator API ============
    
    def observe_tool(self, name: str):
        """
        Decorator to observe tool execution.
        
        Args:
            name: Tool name to log
            
        Example:
            @observer.observe_tool("browser.act")
            def browser_act(url):
                return fetch(url)
        """
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                ref = kwargs.get("ref") or kwargs.get("request_id")
                try:
                    result = func(*args, **kwargs)
                    self.log_tool(name, ok=True, ref=str(ref) if ref else None)
                    return result
                except Exception as e:
                    self.log_tool(name, ok=False, ref=str(ref) if ref else None)
                    raise
            return wrapper
        return decorator
    
    def observe_task(self, name: str):
        """
        Decorator to observe task execution.
        
        Args:
            name: Task name to log
        """
        def decorator(func: Callable) -> Callable:
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                ref = kwargs.get("ref") or kwargs.get("task_id")
                try:
                    result = func(*args, **kwargs)
                    self.log_task(name, ok=True, ref=str(ref) if ref else None)
                    return result
                except Exception as e:
                    self.log_task(name, ok=False, ref=str(ref) if ref else None)
                    raise
            return wrapper
        return decorator
    
    # ============ Context Manager API ============
    
    @contextmanager
    def tool(self, name: str, ref: Optional[str] = None):
        """
        Context manager for tool execution.
        
        Example:
            with observer.tool("browser.act"):
                result = browser.act(url)
        """
        try:
            yield
            self.log_tool(name, ok=True, ref=ref)
        except Exception:
            self.log_tool(name, ok=False, ref=ref)
            raise
    
    @contextmanager
    def task(self, name: str, ref: Optional[str] = None):
        """
        Context manager for task execution.
        
        Example:
            with observer.task("process_data"):
                process(data)
        """
        try:
            yield
            self.log_task(name, ok=True, ref=ref)
        except Exception:
            self.log_task(name, ok=False, ref=ref)
            raise
    
    @contextmanager
    def payment(self, name: str, ref: Optional[str] = None):
        """
        Context manager for payment execution.
        
        Example:
            with observer.payment("x402_transfer", ref=payment_id):
                transfer(amount)
        """
        try:
            yield
            self.log_payment(name, ok=True, ref=ref)
        except Exception:
            self.log_payment(name, ok=False, ref=ref)
            raise
    
    # ============ Commitment API ============
    
    def commit(self) -> Any:
        """
        Manually trigger a commitment.
        
        Returns:
            CommitResult from the engine
        """
        return self.engine.commit()
    
    def commit_offline(self):
        """
        Build and save commitment without submitting on-chain.
        """
        return self.engine.commit_offline()
    
    def should_commit(self) -> bool:
        """Check if we should commit based on cadence rules."""
        return self.engine.logger.should_commit()
    
    def get_event_count(self) -> int:
        """Get current event count in this window."""
        return self.engine.get_event_count()
    
    def get_events(self):
        """Get current window events."""
        return self.engine.get_events()


# ============ OpenClaw Integration Hooks ============

def create_openclaw_hooks(observer: ExecutionObserver) -> dict:
    """
    Create hooks for OpenClaw agent integration.
    
    Returns a dict of hook functions that can be registered with OpenClaw.
    
    Example:
        observer = ExecutionObserver(config)
        hooks = create_openclaw_hooks(observer)
        agent.register_hooks(hooks)
    """
    return {
        "on_tool_start": lambda name, **kwargs: None,  # No-op, we log on completion
        "on_tool_end": lambda name, ok, **kwargs: observer.log_tool(name, ok, kwargs.get("ref")),
        "on_task_start": lambda name, **kwargs: None,
        "on_task_end": lambda name, ok, **kwargs: observer.log_task(name, ok, kwargs.get("ref")),
        "on_heartbeat": lambda: observer.log_heartbeat(ok=True),
        "on_payment": lambda name, ok, ref: observer.log_payment(name, ok, ref),
    }

