"""
Comprehensive TDD tests for SyncManager
Following TDD principles: Red -> Green -> Refactor
"""

import pytest
import tempfile
import os
import json
import hashlib
import time
from unittest.mock import Mock, patch, mock_open
from pathlib import Path

from src.sync_manager import SyncManager, FileState, SyncState


class TestFileState:
    """Test FileState data class"""
    
    def test_file_state_creation(self):
        """Test FileState creation with required fields"""
        # Arrange & Act
        file_state = FileState(
            path="test.md",
            md5_hash="abc123",
            size=1024,
            modified_time=1640995200.0
        )
        
        # Assert
        assert file_state.path == "test.md"
        assert file_state.md5_hash == "abc123"
        assert file_state.size == 1024
        assert file_state.modified_time == 1640995200.0
        assert file_state.joplin_id is None
        assert file_state.last_sync_time is None
    
    def test_file_state_with_joplin_data(self):
        """Test FileState with Joplin synchronization data"""
        # Arrange & Act
        file_state = FileState(
            path="test.md",
            md5_hash="abc123",
            size=1024,
            modified_time=1640995200.0,
            joplin_id="note-123",
            joplin_updated_time=1640995300000,
            last_sync_time=1640995250.0
        )
        
        # Assert
        assert file_state.joplin_id == "note-123"
        assert file_state.joplin_updated_time == 1640995300000
        assert file_state.last_sync_time == 1640995250.0


class TestSyncState:
    """Test SyncState data class"""
    
    def test_sync_state_creation(self):
        """Test SyncState creation with required fields"""
        # Arrange
        files = {
            "test.md": FileState("test.md", "abc123", 1024, 1640995200.0)
        }
        
        # Act
        sync_state = SyncState(
            folder_path="/test/folder",
            joplin_folder_id="folder-123",
            joplin_folder_name="Test Folder",
            last_sync_time=1640995200.0,
            files=files
        )
        
        # Assert
        assert sync_state.folder_path == "/test/folder"
        assert sync_state.joplin_folder_id == "folder-123"
        assert sync_state.joplin_folder_name == "Test Folder"
        assert sync_state.last_sync_time == 1640995200.0
        assert len(sync_state.files) == 1
        assert isinstance(sync_state.deleted_files, set)
        assert len(sync_state.deleted_files) == 0


class TestSyncManager:
    """Test SyncManager class following TDD principles"""
    
    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for tests"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir
    
    @pytest.fixture
    def sync_manager(self, temp_dir):
        """Create SyncManager instance for tests"""
        sync_dir = os.path.join(temp_dir, ".joplin_sync")
        return SyncManager(sync_dir)
    
    def test_sync_manager_initialization(self, temp_dir):
        """Test SyncManager creates sync directory on initialization"""
        # Arrange
        sync_dir = os.path.join(temp_dir, ".joplin_sync")
        
        # Act
        sync_manager = SyncManager(sync_dir)
        
        # Assert
        assert sync_manager.sync_data_dir == sync_dir
        assert os.path.exists(sync_dir)
    
    def test_calculate_file_hash_empty_file(self, sync_manager, temp_dir):
        """Test MD5 hash calculation for empty file"""
        # Arrange
        empty_file = os.path.join(temp_dir, "empty.txt")
        with open(empty_file, 'w') as f:
            f.write("")
        
        # Act
        result = sync_manager.calculate_file_hash(empty_file)
        
        # Assert
        expected_md5 = "d41d8cd98f00b204e9800998ecf8427e"  # MD5 of empty string
        assert result == expected_md5
    
    def test_calculate_file_hash_with_content(self, sync_manager, temp_dir):
        """Test MD5 hash calculation for file with content"""
        # Arrange
        test_file = os.path.join(temp_dir, "test.txt")
        content = "Hello, World!"
        with open(test_file, 'w') as f:
            f.write(content)
        
        # Act
        result = sync_manager.calculate_file_hash(test_file)
        
        # Assert
        expected_md5 = hashlib.md5(content.encode()).hexdigest()
        assert result == expected_md5
    
    def test_calculate_file_hash_nonexistent_file(self, sync_manager):
        """Test MD5 hash calculation for nonexistent file returns empty string"""
        # Arrange
        nonexistent_file = "/path/that/does/not/exist.txt"
        
        # Act
        result = sync_manager.calculate_file_hash(nonexistent_file)
        
        # Assert
        assert result == ""
    
    def test_get_file_state(self, sync_manager, temp_dir):
        """Test getting current state of a file"""
        # Arrange
        test_file = os.path.join(temp_dir, "test.md")
        content = "# Test File\nThis is a test."
        with open(test_file, 'w') as f:
            f.write(content)
        
        # Act
        file_state = sync_manager.get_file_state(test_file)
        
        # Assert
        assert file_state.path == test_file
        assert file_state.md5_hash == hashlib.md5(content.encode()).hexdigest()
        assert file_state.size == len(content.encode())
        assert file_state.modified_time > 0
        assert file_state.joplin_id is None
    
    def test_get_file_state_nonexistent_file(self, sync_manager):
        """Test getting state of nonexistent file"""
        # Arrange
        nonexistent_file = "/path/that/does/not/exist.txt"
        
        # Act
        file_state = sync_manager.get_file_state(nonexistent_file)
        
        # Assert
        assert file_state.path == nonexistent_file
        assert file_state.md5_hash == ""
        assert file_state.size == 0
        assert file_state.modified_time == 0
    
    def test_scan_folder_empty(self, sync_manager, temp_dir):
        """Test scanning empty folder returns empty dict"""
        # Act
        result = sync_manager.scan_folder(temp_dir)
        
        # Assert
        assert result == {}
    
    def test_scan_folder_with_markdown_files(self, sync_manager, temp_dir):
        """Test scanning folder with markdown files"""
        # Arrange
        files = {
            "test1.md": "# Test 1",
            "test2.md": "# Test 2",
            "readme.txt": "This is a readme",
            "script.py": "print('hello')"  # Should be ignored by default
        }
        
        for filename, content in files.items():
            with open(os.path.join(temp_dir, filename), 'w') as f:
                f.write(content)
        
        # Act
        result = sync_manager.scan_folder(temp_dir)
        
        # Assert
        assert len(result) == 3  # Only .md and .txt files
        assert "test1.md" in result
        assert "test2.md" in result
        assert "readme.txt" in result
        assert "script.py" not in result
    
    def test_scan_folder_with_custom_extensions(self, sync_manager, temp_dir):
        """Test scanning folder with custom extensions"""
        # Arrange
        files = {
            "test.md": "# Test",
            "script.py": "print('hello')",
            "data.json": '{"test": true}'
        }
        
        for filename, content in files.items():
            with open(os.path.join(temp_dir, filename), 'w') as f:
                f.write(content)
        
        # Act
        result = sync_manager.scan_folder(temp_dir, extensions=['.py', '.json'])
        
        # Assert
        assert len(result) == 2
        assert "script.py" in result
        assert "data.json" in result
        assert "test.md" not in result
    
    def test_scan_folder_recursive(self, sync_manager, temp_dir):
        """Test scanning folder recursively includes subdirectories"""
        # Arrange
        os.makedirs(os.path.join(temp_dir, "subdir"))
        
        files = {
            "root.md": "# Root",
            os.path.join("subdir", "sub.md"): "# Sub"
        }
        
        for filepath, content in files.items():
            full_path = os.path.join(temp_dir, filepath)
            with open(full_path, 'w') as f:
                f.write(content)
        
        # Act
        result = sync_manager.scan_folder(temp_dir)
        
        # Assert
        assert len(result) == 2
        assert "root.md" in result
        assert os.path.join("subdir", "sub.md") in result
    
    def test_scan_folder_nonexistent(self, sync_manager):
        """Test scanning nonexistent folder returns empty dict"""
        # Act
        result = sync_manager.scan_folder("/path/that/does/not/exist")
        
        # Assert
        assert result == {}
    
    def test_detect_changes_no_previous_state(self, sync_manager, temp_dir):
        """Test detecting changes with no previous sync state"""
        # Arrange
        current_files = {
            "test1.md": FileState("test1.md", "abc123", 100, 1640995200.0),
            "test2.md": FileState("test2.md", "def456", 200, 1640995300.0)
        }
        
        # Act
        new, modified, deleted = sync_manager.detect_changes(current_files, None)
        
        # Assert
        assert new == {"test1.md", "test2.md"}
        assert modified == set()
        assert deleted == set()
    
    def test_detect_changes_with_modifications(self, sync_manager):
        """Test detecting modified files"""
        # Arrange
        previous_files = {
            "test1.md": FileState("test1.md", "abc123", 100, 1640995200.0),
            "test2.md": FileState("test2.md", "def456", 200, 1640995300.0)
        }
        previous_state = SyncState(
            folder_path="/test",
            joplin_folder_id="folder-123",
            joplin_folder_name="Test",
            last_sync_time=1640995000.0,
            files=previous_files
        )
        
        current_files = {
            "test1.md": FileState("test1.md", "abc123", 100, 1640995200.0),  # Unchanged
            "test2.md": FileState("test2.md", "new_hash", 250, 1640995400.0)  # Modified
        }
        
        # Act
        new, modified, deleted = sync_manager.detect_changes(current_files, previous_state)
        
        # Assert
        assert new == set()
        assert modified == {"test2.md"}
        assert deleted == set()
    
    def test_detect_changes_with_deletions(self, sync_manager):
        """Test detecting deleted files"""
        # Arrange
        previous_files = {
            "test1.md": FileState("test1.md", "abc123", 100, 1640995200.0),
            "test2.md": FileState("test2.md", "def456", 200, 1640995300.0),
            "test3.md": FileState("test3.md", "ghi789", 150, 1640995250.0)
        }
        previous_state = SyncState(
            folder_path="/test",
            joplin_folder_id="folder-123",
            joplin_folder_name="Test",
            last_sync_time=1640995000.0,
            files=previous_files
        )
        
        current_files = {
            "test1.md": FileState("test1.md", "abc123", 100, 1640995200.0)
            # test2.md and test3.md are missing (deleted)
        }
        
        # Act
        new, modified, deleted = sync_manager.detect_changes(current_files, previous_state)
        
        # Assert
        assert new == set()
        assert modified == set()
        assert deleted == {"test2.md", "test3.md"}
    
    def test_detect_changes_mixed_scenario(self, sync_manager):
        """Test detecting changes with new, modified, and deleted files"""
        # Arrange
        previous_files = {
            "unchanged.md": FileState("unchanged.md", "abc123", 100, 1640995200.0),
            "modified.md": FileState("modified.md", "def456", 200, 1640995300.0),
            "deleted.md": FileState("deleted.md", "ghi789", 150, 1640995250.0)
        }
        previous_state = SyncState(
            folder_path="/test",
            joplin_folder_id="folder-123",
            joplin_folder_name="Test",
            last_sync_time=1640995000.0,
            files=previous_files
        )
        
        current_files = {
            "unchanged.md": FileState("unchanged.md", "abc123", 100, 1640995200.0),  # Unchanged
            "modified.md": FileState("modified.md", "new_hash", 250, 1640995400.0),  # Modified
            "new.md": FileState("new.md", "jkl012", 300, 1640995500.0)  # New
            # deleted.md is missing
        }
        
        # Act
        new, modified, deleted = sync_manager.detect_changes(current_files, previous_state)
        
        # Assert
        assert new == {"new.md"}
        assert modified == {"modified.md"}
        assert deleted == {"deleted.md"}
    
    def test_should_sync_from_joplin_never_synced(self, sync_manager):
        """Test should sync from Joplin when never synced before"""
        # Arrange
        file_state = FileState("test.md", "abc123", 100, 1640995200.0)
        joplin_updated_time = 1640995300000  # Joplin time in milliseconds
        
        # Act
        result = sync_manager.should_sync_from_joplin(file_state, joplin_updated_time)
        
        # Assert
        assert result is True
    
    def test_should_sync_from_joplin_joplin_newer(self, sync_manager):
        """Test should sync from Joplin when Joplin version is newer"""
        # Arrange
        file_state = FileState(
            "test.md", "abc123", 100, 1640995200.0,
            last_sync_time=1640995100.0  # Last sync before both updates
        )
        joplin_updated_time = 1640995300000  # Joplin updated after local file
        
        # Act
        result = sync_manager.should_sync_from_joplin(file_state, joplin_updated_time)
        
        # Assert
        assert result is True
    
    def test_should_sync_from_joplin_local_newer(self, sync_manager):
        """Test should not sync from Joplin when local version is newer"""
        # Arrange
        file_state = FileState(
            "test.md", "abc123", 100, 1640995400.0,  # Local file newer
            last_sync_time=1640995100.0
        )
        joplin_updated_time = 1640995300000  # Joplin updated before local file
        
        # Act
        result = sync_manager.should_sync_from_joplin(file_state, joplin_updated_time)
        
        # Assert
        assert result is False
    
    def test_get_sync_state_file_path(self, sync_manager, temp_dir):
        """Test getting sync state file path"""
        # Arrange
        folder_path = "/test/folder/path"
        
        # Act
        result = sync_manager.get_sync_state_file(folder_path)
        
        # Assert
        expected_hash = hashlib.md5(folder_path.encode('utf-8')).hexdigest()[:16]
        expected_path = os.path.join(sync_manager.sync_data_dir, f"sync_state_{expected_hash}.json")
        assert result == expected_path
    
    def test_save_and_load_sync_state(self, sync_manager, temp_dir):
        """Test saving and loading sync state"""
        # Arrange
        files = {
            "test.md": FileState(
                "test.md", "abc123", 100, 1640995200.0,
                joplin_id="note-123", last_sync_time=1640995250.0
            )
        }
        sync_state = SyncState(
            folder_path="/test/folder",
            joplin_folder_id="folder-123",
            joplin_folder_name="Test Folder",
            last_sync_time=1640995300.0,
            files=files,
            deleted_files={"deleted.md"}
        )
        
        # Act
        sync_manager.save_sync_state(sync_state)
        loaded_state = sync_manager.load_sync_state("/test/folder")
        
        # Assert
        assert loaded_state is not None
        assert loaded_state.folder_path == sync_state.folder_path
        assert loaded_state.joplin_folder_id == sync_state.joplin_folder_id
        assert loaded_state.joplin_folder_name == sync_state.joplin_folder_name
        assert loaded_state.last_sync_time == sync_state.last_sync_time
        assert len(loaded_state.files) == 1
        assert "test.md" in loaded_state.files
        assert loaded_state.files["test.md"].joplin_id == "note-123"
        assert loaded_state.deleted_files == {"deleted.md"}
    
    def test_load_sync_state_nonexistent(self, sync_manager):
        """Test loading sync state for nonexistent folder returns None"""
        # Act
        result = sync_manager.load_sync_state("/nonexistent/folder")
        
        # Assert
        assert result is None
    
    @patch('builtins.open', side_effect=json.JSONDecodeError("test", "doc", 0))
    def test_load_sync_state_corrupted_file(self, mock_file, sync_manager, temp_dir):
        """Test loading corrupted sync state file returns None"""
        # Arrange
        folder_path = "/test/folder"
        state_file = sync_manager.get_sync_state_file(folder_path)
        
        # Create a file that exists but will cause JSON decode error
        os.makedirs(os.path.dirname(state_file), exist_ok=True)
        with open(state_file, 'w') as f:
            f.write("invalid json")
        
        # Act
        result = sync_manager.load_sync_state(folder_path)
        
        # Assert
        assert result is None
    
    def test_create_initial_sync_state(self, sync_manager):
        """Test creating initial sync state for a folder"""
        # Arrange
        folder_path = "/test/folder"
        joplin_folder_id = "folder-123"
        joplin_folder_name = "Test Folder"
        
        # Act
        with patch('time.time', return_value=1640995300.0):
            sync_state = sync_manager.create_initial_sync_state(
                folder_path, joplin_folder_id, joplin_folder_name
            )
        
        # Assert
        assert sync_state.folder_path == folder_path
        assert sync_state.joplin_folder_id == joplin_folder_id
        assert sync_state.joplin_folder_name == joplin_folder_name
        assert sync_state.last_sync_time == 1640995300.0
        assert len(sync_state.files) == 0
        assert len(sync_state.deleted_files) == 0