#!/usr/bin/env python3
"""
Edge Server with EDF (Earliest Deadline First) scheduling
Simplified but accurate implementation
"""

import heapq
import threading
import time
import logging
from dataclasses import dataclass
from typing import Optional, Dict, List
from core import Task, SystemConfig

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(message)s')
logger = logging.getLogger('EdgeServer')

@dataclass
class EdgeTask:
    """Task wrapper for edge server processing"""
    task: Task
    arrival_time: float
    absolute_deadline: float
    completion_callback: Optional[callable] = None
    
    def __lt__(self, other):
        """For heap ordering by deadline (EDF)"""
        return self.absolute_deadline < other.absolute_deadline

class EdgeServer:
    """Simplified Edge Server with EDF scheduling"""
    
    def __init__(self, config: SystemConfig):
        self.config = config
        self.f_edge = config.f_edge
        
        # Task queue (EDF heap)
        self.task_queue: List[EdgeTask] = []
        self.queue_lock = threading.Lock()
        
        # Current execution state
        self.current_task: Optional[EdgeTask] = None
        self.current_task_start_time = 0.0
        self.current_task_expected_duration = 0.0
        
        # Statistics
        self.completed_tasks = 0
        self.total_wait_time = 0.0
        self.total_compute_time = 0.0
        
        # Start worker thread
        self.running = True
        self.worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self.worker_thread.start()
        
        logger.info(f"Edge server started with f_edge = {self.f_edge/1e9:.1f} GHz")
    
    def submit_task(self, task: Task, completion_callback: Optional[callable] = None) -> float:
        """
        Submit a task to the edge server
        Returns: estimated completion time
        """
        arrival_time = time.time()
        absolute_deadline = arrival_time + task.deadline_s
        
        edge_task = EdgeTask(
            task=task,
            arrival_time=arrival_time,
            absolute_deadline=absolute_deadline,
            completion_callback=completion_callback
        )
        
        with self.queue_lock:
            heapq.heappush(self.task_queue, edge_task)
            queue_size = len(self.task_queue)
        
        logger.debug(f"Task {task.task_id} queued (queue size: {queue_size})")
        
        # Return estimated completion time
        return arrival_time + self.get_backlog_estimate()
    
    def get_backlog_estimate(self) -> float:
        """
        Get estimated time until all current tasks complete
        This is t_q_edge in the LJC algorithm
        """
        with self.queue_lock:
            # Current task remaining time
            current_remaining = 0.0
            if self.current_task:
                elapsed = time.time() - self.current_task_start_time
                current_remaining = max(0, self.current_task_expected_duration - elapsed)
            
            # Queued tasks time
            queued_time = 0.0
            for edge_task in self.task_queue:
                compute_time = edge_task.task.cycles / self.f_edge
                queued_time += compute_time
            
            return current_remaining + queued_time
    
    def get_queue_wait_estimate(self) -> float:
        """Get estimated wait time for a new task (before execution starts)"""
        return self.get_backlog_estimate()
    
    def _worker_loop(self):
        """Main worker thread that processes tasks in EDF order"""
        while self.running:
            edge_task = None
            
            # Get next task from EDF queue
            with self.queue_lock:
                if self.task_queue:
                    edge_task = heapq.heappop(self.task_queue)
            
            if not edge_task:
                time.sleep(0.001)  # Small sleep when idle
                continue
            
            # Execute the task
            self._execute_task(edge_task)
    
    def _execute_task(self, edge_task: EdgeTask):
        """Execute a single task"""
        task = edge_task.task
        start_time = time.time()
        wait_time = start_time - edge_task.arrival_time
        
        # Calculate computation time
        compute_time = task.cycles / self.f_edge
        
        # Update current task tracking
        self.current_task = edge_task
        self.current_task_start_time = start_time
        self.current_task_expected_duration = compute_time
        
        logger.debug(f"Executing task {task.task_id}: {compute_time:.3f}s compute")
        
        # Simulate computation
        time.sleep(compute_time)
        
        # Task completed
        end_time = time.time()
        actual_compute_time = end_time - start_time
        
        # Clear current task
        self.current_task = None
        
        # Update statistics
        with self.queue_lock:
            self.completed_tasks += 1
            self.total_wait_time += wait_time
            self.total_compute_time += actual_compute_time
        
        # Check deadline
        deadline_met = end_time <= edge_task.absolute_deadline
        
        logger.debug(f"Task {task.task_id} completed: {actual_compute_time:.3f}s, "
                    f"deadline_met={deadline_met}")
        
        # Call completion callback if provided
        if edge_task.completion_callback:
            result = {
                'wait_time': wait_time,
                'compute_time': actual_compute_time,
                'completion_time': end_time,
                'deadline_met': deadline_met
            }
            edge_task.completion_callback(result)
    
    def get_status(self) -> Dict:
        """Get current server status"""
        with self.queue_lock:
            avg_wait = self.total_wait_time / max(1, self.completed_tasks)
            avg_compute = self.total_compute_time / max(1, self.completed_tasks)
            
            return {
                'queue_size': len(self.task_queue),
                'backlog_seconds': self.get_backlog_estimate(),
                'completed_tasks': self.completed_tasks,
                'avg_wait_time': avg_wait,
                'avg_compute_time': avg_compute,
                'f_edge_ghz': self.f_edge / 1e9,
                'current_task': self.current_task.task.task_id if self.current_task else None
            }
    
    def stop(self):
        """Stop the edge server"""
        self.running = False
        if self.worker_thread.is_alive():
            self.worker_thread.join(timeout=1.0)
        logger.info("Edge server stopped")
    
    def reset(self):
        """Reset server statistics and queue"""
        with self.queue_lock:
            self.task_queue.clear()
            self.completed_tasks = 0
            self.total_wait_time = 0.0
            self.total_compute_time = 0.0
            self.current_task = None

class EdgeServerSynchronous:
    """Synchronous version of edge server for testing (no threading)"""
    
    def __init__(self, config: SystemConfig):
        self.config = config
        self.f_edge = config.f_edge
        self.task_queue: List[EdgeTask] = []
        self.completed_tasks = 0
        self.total_compute_time = 0.0
        
        logger.info(f"Synchronous edge server initialized")
    
    def submit_task_sync(self, task: Task) -> Dict:
        """Submit and immediately execute a task (for testing)"""
        start_time = time.time()
        compute_time = task.cycles / self.f_edge
        
        logger.debug(f"Synchronously executing task {task.task_id}")
        
        # Simulate computation
        time.sleep(compute_time)
        
        end_time = time.time()
        actual_compute_time = end_time - start_time
        deadline_met = actual_compute_time <= task.deadline_s
        
        self.completed_tasks += 1
        self.total_compute_time += actual_compute_time
        
        return {
            'wait_time': 0.0,  # No queue wait in sync version
            'compute_time': actual_compute_time,
            'completion_time': end_time,
            'deadline_met': deadline_met
        }
    
    def submit_task(self, task: Task, completion_callback: Optional[callable] = None) -> float:
        """Submit task with callback compatibility (synchronous execution)"""
        result = self.submit_task_sync(task)
        
        # Call the callback immediately with the result
        if completion_callback:
            completion_callback(result)
        
        # Return estimated completion time (immediate for sync)
        return time.time()
    
    def get_backlog_estimate(self) -> float:
        """Always 0 for synchronous version"""
        return 0.0
    
    def get_status(self) -> Dict:
        """Get server statistics for synchronous version"""
        avg_compute = self.total_compute_time / max(1, self.completed_tasks)
        
        return {
            'queue_size': 0,
            'backlog_seconds': 0.0,
            'completed_tasks': self.completed_tasks,
            'avg_wait_time': 0.0,
            'avg_compute_time': avg_compute,
            'f_edge_ghz': self.f_edge / 1e9,
            'current_task': None
        }
    
    def get_queue_wait_estimate(self) -> float:
        """Always 0 for synchronous version"""
        return 0.0
    
    def reset(self):
        """Reset synchronous server statistics"""
        self.completed_tasks = 0
        self.total_compute_time = 0.0

def test_edge_server():
    """Test the edge server functionality"""
    print("Testing Edge Server...")
    
    config = SystemConfig()
    
    # Test synchronous version first
    print("\n1. Testing Synchronous Edge Server:")
    sync_server = EdgeServerSynchronous(config)
    
    test_task = Task(
        task_id="test_sync",
        arrival_time=time.time(),
        cycles=1e8,  # 100M cycles
        input_size_bits=1e6,
        deadline_s=1.0
    )
    
    result = sync_server.submit_task_sync(test_task)
    print(f"   Sync result: compute_time={result['compute_time']:.3f}s, "
          f"deadline_met={result['deadline_met']}")
    
    # Test asynchronous version
    print("\n2. Testing Asynchronous Edge Server:")
    async_server = EdgeServer(config)
    
    try:
        results = []
        
        def callback(result):
            results.append(result)
        
        # Submit multiple tasks
        for i in range(3):
            task = Task(
                task_id=f"test_async_{i}",
                arrival_time=time.time(),
                cycles=5e7,  # 50M cycles each
                input_size_bits=1e6,
                deadline_s=0.5
            )
            async_server.submit_task(task, callback)
        
        # Wait for completion
        time.sleep(2.0)
        
        status = async_server.get_status()
        print(f"   Final status: completed={status['completed_tasks']}, "
              f"queue_size={status['queue_size']}")
        print(f"   Results collected: {len(results)}")
        
    finally:
        async_server.stop()
    
    print("✓ Edge server tests completed")

if __name__ == '__main__':
    test_edge_server()
