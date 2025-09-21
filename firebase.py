import firebase_admin
from firebase_admin import credentials, firestore
import datetime
from typing import List, Dict, Any, Union, Optional
import streamlit as st
import os

def init_firebase():
    """Initialize firebase app with better error handling"""
    if not firebase_admin._apps:
        try:
            # Try to load from Streamlit secrets first (for deployment)
            if hasattr(st, 'secrets') and 'firebase' in st.secrets:
                cred = credentials.Certificate(dict(st.secrets['firebase']))
            else:
                # Fallback to local file (for development)
                info = r"firebase_key\spaced-b2e93-firebase-adminsdk-fbsvc-40c2cfa9d3.json"
                if not os.path.exists(info):
                    raise FileNotFoundError(f"Firebase credentials file not found: {info}")
                cred = credentials.Certificate(info)
            
            firebase_admin.initialize_app(cred)
            return firestore.client()
        except Exception as e:
            st.error(f"Failed to initialize Firebase: {e}")
            raise e
    return firestore.client()

# Global database instance
db = None

def get_db():
    """Get database client with lazy initialization"""
    global db
    if db is None:
        db = init_firebase()
    return db

def insert_task(task_data: Union[str, Dict[str, Any]], intervals: Optional[List[int]] = None) -> str:
    """
    Insert a new task into the database.
    
    Args:
        task_data: Either a string (task name) for backward compatibility, 
                  or a dictionary with full task data
        intervals: List of intervals (used only if task_data is a string)
    
    Returns:
        str: Document ID of the created task
    """
    client = get_db()
    doc_ref = client.collection('tasks').document()
    
    # Handle backward compatibility
    if isinstance(task_data, str):
        # Old format: insert_task("task name", [1, 2, 3])
        data = {
            "task_name": task_data,
            "intervals": intervals or [],
            "priority": "Medium",
            "category": "General",
            "pattern": "Custom",
            "reminder_time": "09:00",
            "date_created": datetime.datetime.utcnow().isoformat(),
            "is_active": True
        }
    else:
        # New format: insert_task({"task_name": "...", "intervals": [...], ...})
        data = {
            "task_name": task_data.get("task_name", ""),
            "intervals": task_data.get("intervals", []),
            "priority": task_data.get("priority", "Medium"),
            "category": task_data.get("category", "General"),
            "pattern": task_data.get("pattern", "Custom"),
            "reminder_time": task_data.get("reminder_time", "09:00"),
            "date_created": datetime.datetime.utcnow().isoformat(),
            "is_active": True
        }
    
    try:
        doc_ref.set(data)
        return doc_ref.id
    except Exception as e:
        st.error(f"Error inserting task: {e}")
        raise e

def get_all_tasks(include_inactive: bool = False) -> Dict[str, Dict[str, Any]]:
    """
    Retrieve all tasks from the database.
    
    Args:
        include_inactive: Whether to include deactivated tasks
    
    Returns:
        Dict[str, Dict[str, Any]]: Dictionary mapping task IDs to task data
    """
    client = get_db()
    tasks = {}
    
    try:
        if include_inactive:
            docs = client.collection("tasks").stream()
        else:
            docs = client.collection("tasks").where("is_active", "==", True).stream()
        
        for doc in docs:
            d = doc.to_dict()
            if d:  # Ensure document data exists
                tasks[doc.id] = {
                    "task_name": d.get("task_name", ""),
                    "date_created": d.get("date_created", datetime.datetime.utcnow().isoformat()),
                    "is_active": d.get("is_active", True),
                    "intervals": d.get("intervals", []),
                    "priority": d.get("priority", "Medium"),
                    "category": d.get("category", "General"),
                    "pattern": d.get("pattern", "Custom"),
                    "reminder_time": d.get("reminder_time", "09:00")
                }
        
        return tasks
    
    except Exception as e:
        st.error(f"Error retrieving tasks: {e}")
        return {}

def get_task_by_id(task_id: str) -> Optional[Dict[str, Any]]:
    """
    Get a specific task by ID.
    
    Args:
        task_id: The document ID of the task
    
    Returns:
        Optional[Dict[str, Any]]: Task data or None if not found
    """
    client = get_db()
    
    try:
        doc = client.collection('tasks').document(task_id).get()
        if doc.exists:
            d = doc.to_dict()
            return {
                "task_name": d.get("task_name", ""),
                "date_created": d.get("date_created", datetime.datetime.utcnow().isoformat()),
                "is_active": d.get("is_active", True),
                "intervals": d.get("intervals", []),
                "priority": d.get("priority", "Medium"),
                "category": d.get("category", "General"),
                "pattern": d.get("pattern", "Custom"),
                "reminder_time": d.get("reminder_time", "09:00")
            }
        return None
    except Exception as e:
        st.error(f"Error getting task {task_id}: {e}")
        return None

def update_task(task_id: str, updates: Dict[str, Any]) -> bool:
    """
    Update a specific task.
    
    Args:
        task_id: The document ID of the task
        updates: Dictionary of fields to update
    
    Returns:
        bool: True if successful, False otherwise
    """
    client = get_db()
    
    try:
        # Add update timestamp
        updates['last_updated'] = datetime.datetime.utcnow().isoformat()
        
        client.collection('tasks').document(task_id).update(updates)
        return True
    except Exception as e:
        st.error(f"Error updating task {task_id}: {e}")
        return False

def deactivate(task_id: str) -> bool:
    """
    Deactivate a task (soft delete).
    
    Args:
        task_id: The document ID of the task to deactivate
    
    Returns:
        bool: True if successful, False otherwise
    """
    client = get_db()
    
    try:
        client.collection('tasks').document(task_id).update({
            "is_active": False,
            "deactivated_date": datetime.datetime.utcnow().isoformat()
        })
        return True
    except Exception as e:
        st.error(f"Error deactivating task {task_id}: {e}")
        return False

def permanently_delete_task(task_id: str) -> bool:
    """
    Permanently delete a task from the database.
    
    Args:
        task_id: The document ID of the task to delete
    
    Returns:
        bool: True if successful, False otherwise
    """
    client = get_db()
    
    try:
        client.collection('tasks').document(task_id).delete()
        return True
    except Exception as e:
        st.error(f"Error deleting task {task_id}: {e}")
        return False

def log_reminder(task_id: str, status: str, additional_data: Optional[Dict[str, Any]] = None) -> str:
    """
    Log a reminder event.
    
    Args:
        task_id: The task ID this reminder is for
        status: Status of the reminder (e.g., 'sent', 'failed', 'completed')
        additional_data: Optional additional data to log
    
    Returns:
        str: Document ID of the log entry
    """
    client = get_db()
    
    try:
        log_data = {
            "task_id": task_id,
            "reminder_date": datetime.datetime.utcnow().isoformat(),
            "status": status
        }
        
        if additional_data:
            log_data.update(additional_data)
        
        doc_ref = client.collection("reminder_log").add(log_data)
        return doc_ref[1].id  # doc_ref is a tuple (timestamp, DocumentReference)
    except Exception as e:
        st.error(f"Error logging reminder: {e}")
        raise e

def get_reminder_logs(task_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    """
    Get reminder logs, optionally filtered by task ID.
    
    Args:
        task_id: Optional task ID to filter by
        limit: Maximum number of logs to return
    
    Returns:
        List[Dict[str, Any]]: List of reminder log entries
    """
    client = get_db()
    
    try:
        query = client.collection("reminder_log")
        
        if task_id:
            query = query.where("task_id", "==", task_id)
        
        query = query.order_by("reminder_date", direction=firestore.Query.DESCENDING).limit(limit)
        
        logs = []
        for doc in query.stream():
            log_data = doc.to_dict()
            log_data['log_id'] = doc.id
            logs.append(log_data)
        
        return logs
    except Exception as e:
        st.error(f"Error retrieving reminder logs: {e}")
        return []

def get_tasks_by_category(category: str) -> Dict[str, Dict[str, Any]]:
    """
    Get all active tasks in a specific category.
    
    Args:
        category: The category to filter by
    
    Returns:
        Dict[str, Dict[str, Any]]: Dictionary of tasks in the category
    """
    client = get_db()
    tasks = {}
    
    try:
        docs = client.collection("tasks").where("is_active", "==", True).where("category", "==", category).stream()
        
        for doc in docs:
            d = doc.to_dict()
            if d:
                tasks[doc.id] = {
                    "task_name": d.get("task_name", ""),
                    "date_created": d.get("date_created", datetime.datetime.utcnow().isoformat()),
                    "is_active": d.get("is_active", True),
                    "intervals": d.get("intervals", []),
                    "priority": d.get("priority", "Medium"),
                    "category": d.get("category", "General"),
                    "pattern": d.get("pattern", "Custom"),
                    "reminder_time": d.get("reminder_time", "09:00")
                }
        
        return tasks
    except Exception as e:
        st.error(f"Error retrieving tasks for category {category}: {e}")
        return {}

def get_tasks_by_priority(priority: str) -> Dict[str, Dict[str, Any]]:
    """
    Get all active tasks with a specific priority.
    
    Args:
        priority: The priority level to filter by
    
    Returns:
        Dict[str, Dict[str, Any]]: Dictionary of tasks with the specified priority
    """
    client = get_db()
    tasks = {}
    
    try:
        docs = client.collection("tasks").where("is_active", "==", True).where("priority", "==", priority).stream()
        
        for doc in docs:
            d = doc.to_dict()
            if d:
                tasks[doc.id] = {
                    "task_name": d.get("task_name", ""),
                    "date_created": d.get("date_created", datetime.datetime.utcnow().isoformat()),
                    "is_active": d.get("is_active", True),
                    "intervals": d.get("intervals", []),
                    "priority": d.get("priority", "Medium"),
                    "category": d.get("category", "General"),
                    "pattern": d.get("pattern", "Custom"),
                    "reminder_time": d.get("reminder_time", "09:00")
                }
        
        return tasks
    except Exception as e:
        st.error(f"Error retrieving tasks for priority {priority}: {e}")
        return {}

def get_database_stats() -> Dict[str, Any]:
    """
    Get statistics about the database.
    
    Returns:
        Dict[str, Any]: Database statistics
    """
    client = get_db()
    
    try:
        # Count active tasks
        active_tasks = len(list(client.collection("tasks").where("is_active", "==", True).stream()))
        
        # Count inactive tasks
        inactive_tasks = len(list(client.collection("tasks").where("is_active", "==", False).stream()))
        
        # Count reminder logs
        reminder_logs = len(list(client.collection("reminder_log").stream()))
        
        return {
            "active_tasks": active_tasks,
            "inactive_tasks": inactive_tasks,
            "total_tasks": active_tasks + inactive_tasks,
            "reminder_logs": reminder_logs
        }
    except Exception as e:
        st.error(f"Error getting database stats: {e}")
        return {
            "active_tasks": 0,
            "inactive_tasks": 0,
            "total_tasks": 0,
            "reminder_logs": 0
        }

# Utility functions
def cleanup_old_logs(days_old: int = 30) -> int:
    """
    Delete reminder logs older than specified days.
    
    Args:
        days_old: Number of days old for logs to be considered for deletion
    
    Returns:
        int: Number of logs deleted
    """
    client = get_db()
    
    try:
        cutoff_date = datetime.datetime.utcnow() - datetime.timedelta(days=days_old)
        cutoff_iso = cutoff_date.isoformat()
        
        old_logs = client.collection("reminder_log").where("reminder_date", "<", cutoff_iso).stream()
        
        deleted_count = 0
        batch = client.batch()
        
        for doc in old_logs:
            batch.delete(doc.reference)
            deleted_count += 1
        
        if deleted_count > 0:
            batch.commit()
        
        return deleted_count
    except Exception as e:
        st.error(f"Error cleaning up old logs: {e}")
        return 0

if __name__ == "__main__":
    # Test the functions
    try:
        # Test basic functionality
        print("Testing database connection...")
        stats = get_database_stats()
        print(f"Database stats: {stats}")
        
        # Test retrieving tasks
        tasks = get_all_tasks()
        print(f"Found {len(tasks)} active tasks")
        
        for task_id, task_data in tasks.items():
            print(f"- {task_data['task_name']} ({task_data.get('category', 'General')})")
    
    except Exception as e:
        print(f"Error testing database: {e}")