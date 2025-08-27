"""
Claude-Joplin Bridge: Folder Sync Management
Handles bidirectional synchronization between local folders and Joplin notes
"""

import os
import json
import hashlib
import time
from datetime import datetime
from typing import Dict, List, Set, Optional, Tuple, Any
from dataclasses import dataclass, asdict
from pathlib import Path


@dataclass
class FileState:
    """Represents the state of a file for sync tracking"""
    path: str
    md5_hash: str
    size: int
    modified_time: float
    joplin_id: Optional[str] = None
    joplin_updated_time: Optional[int] = None
    last_sync_time: Optional[float] = None


@dataclass
class SyncState:
    """Overall sync state for a folder"""
    folder_path: str
    joplin_folder_id: str
    joplin_folder_name: str
    last_sync_time: float
    files: Dict[str, FileState]
    deleted_files: Set[str] = None
    
    def __post_init__(self):
        if self.deleted_files is None:
            self.deleted_files = set()


class SyncManager:
    """Manages synchronization state and operations"""
    
    def __init__(self, sync_data_dir: str = ".joplin_sync"):
        """Initialize sync manager with data directory"""
        self.sync_data_dir = sync_data_dir
        self.ensure_sync_dir()
    
    def ensure_sync_dir(self):
        """Ensure sync data directory exists"""
        if not os.path.exists(self.sync_data_dir):
            os.makedirs(self.sync_data_dir)
    
    def get_sync_state_file(self, folder_path: str) -> str:
        """Get sync state file path for a folder"""
        folder_hash = hashlib.md5(folder_path.encode('utf-8')).hexdigest()[:16]
        return os.path.join(self.sync_data_dir, f"sync_state_{folder_hash}.json")
    
    def load_sync_state(self, folder_path: str) -> Optional[SyncState]:
        """Load sync state from file"""
        state_file = self.get_sync_state_file(folder_path)
        if not os.path.exists(state_file):
            return None
        
        try:
            with open(state_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Convert file states back to FileState objects
            files = {}
            for path, file_data in data.get('files', {}).items():
                files[path] = FileState(**file_data)
            
            return SyncState(
                folder_path=data['folder_path'],
                joplin_folder_id=data['joplin_folder_id'],
                joplin_folder_name=data['joplin_folder_name'],
                last_sync_time=data['last_sync_time'],
                files=files,
                deleted_files=set(data.get('deleted_files', []))
            )
        except Exception as e:
            print(f"Warning: Could not load sync state: {e}")
            return None
    
    def save_sync_state(self, sync_state: SyncState):
        """Save sync state to file"""
        state_file = self.get_sync_state_file(sync_state.folder_path)
        
        try:
            # Convert to serializable format
            data = asdict(sync_state)
            data['files'] = {path: asdict(file_state) for path, file_state in sync_state.files.items()}
            data['deleted_files'] = list(sync_state.deleted_files)
            
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Warning: Could not save sync state: {e}")
    
    def calculate_file_hash(self, file_path: str) -> str:
        """Calculate MD5 hash of file"""
        try:
            hash_md5 = hashlib.md5()
            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()
        except Exception:
            return ""
    
    def get_file_state(self, file_path: str) -> FileState:
        """Get current state of a file"""
        try:
            stat = os.stat(file_path)
            return FileState(
                path=file_path,
                md5_hash=self.calculate_file_hash(file_path),
                size=stat.st_size,
                modified_time=stat.st_mtime
            )
        except Exception:
            # File might have been deleted
            return FileState(
                path=file_path,
                md5_hash="",
                size=0,
                modified_time=0
            )
    
    def scan_folder(self, folder_path: str, extensions: List[str] = None) -> Dict[str, FileState]:
        """Scan folder and return current file states"""
        file_states = {}
        
        if not os.path.exists(folder_path):
            return file_states
        
        # Default extensions if not specified
        if extensions is None:
            extensions = ['.md', '.txt', '.rst', '.org']
        
        for root, dirs, files in os.walk(folder_path):
            for file in files:
                file_path = os.path.join(root, file)
                file_ext = os.path.splitext(file)[1].lower()
                
                # Filter by extensions
                if extensions and file_ext not in extensions:
                    continue
                
                # Get relative path for consistent tracking
                rel_path = os.path.relpath(file_path, folder_path)
                file_states[rel_path] = self.get_file_state(file_path)
        
        return file_states
    
    def detect_changes(self, current_files: Dict[str, FileState], 
                      previous_state: Optional[SyncState]) -> Tuple[Set[str], Set[str], Set[str]]:
        """Detect new, modified, and deleted files"""
        if not previous_state:
            # First sync - everything is new
            return set(current_files.keys()), set(), set()
        
        previous_files = previous_state.files
        
        current_paths = set(current_files.keys())
        previous_paths = set(previous_files.keys())
        
        # New files
        new_files = current_paths - previous_paths
        
        # Deleted files
        deleted_files = previous_paths - current_paths
        
        # Modified files (same path but different hash or modification time)
        modified_files = set()
        for path in current_paths & previous_paths:
            current_file = current_files[path]
            previous_file = previous_files[path]
            
            if (current_file.md5_hash != previous_file.md5_hash or
                current_file.modified_time > previous_file.modified_time):
                modified_files.add(path)
        
        return new_files, modified_files, deleted_files
    
    def should_sync_from_joplin(self, file_state: FileState, joplin_updated_time: int) -> bool:
        """Determine if file should be updated from Joplin"""
        if not file_state.last_sync_time:
            return True  # Never synced before
        
        # Convert Joplin timestamp (milliseconds) to seconds
        joplin_time = joplin_updated_time / 1000.0
        
        # Joplin was updated after last sync and after local file
        return (joplin_time > file_state.last_sync_time and 
                joplin_time > file_state.modified_time)
    
    def create_initial_sync_state(self, folder_path: str, joplin_folder_id: str, 
                                joplin_folder_name: str) -> SyncState:
        """Create initial sync state for a folder"""
        return SyncState(
            folder_path=folder_path,
            joplin_folder_id=joplin_folder_id,
            joplin_folder_name=joplin_folder_name,
            last_sync_time=time.time(),
            files={},
            deleted_files=set()
        )