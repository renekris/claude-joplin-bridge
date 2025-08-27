"""
Comprehensive TDD tests for JoplinClient
Following TDD principles: Red -> Green -> Refactor
"""

import pytest
import json
import os
import tempfile
from unittest.mock import Mock, patch, MagicMock
import requests

from src.joplin_client import JoplinClient, safe_print


class TestSafePrint:
    """Test safe_print function for Windows console compatibility"""
    
    def test_safe_print_normal_text(self, capsys):
        """Test safe_print with normal ASCII text"""
        # Arrange
        text = "Hello, World!"
        
        # Act
        safe_print(text)
        
        # Assert
        captured = capsys.readouterr()
        assert captured.out.strip() == text
    
    @patch('builtins.print', side_effect=UnicodeEncodeError('ascii', '\u2713', 0, 1, 'error'))
    def test_safe_print_unicode_error(self, mock_print, capsys):
        """Test safe_print handles Unicode encoding errors"""
        # Arrange
        text = "Test  Unicode"
        
        # Act
        safe_print(text)
        
        # Assert
        # Should fallback to ASCII representation
        assert mock_print.call_count >= 1


class TestJoplinClientInitialization:
    """Test JoplinClient initialization and token handling"""
    
    def test_init_with_explicit_token(self):
        """Test initialization with explicitly provided token"""
        # Arrange
        token = "test-token-123"
        
        # Act
        client = JoplinClient(token=token)
        
        # Assert
        assert client.token == token
        assert client.base_url == "http://localhost:41184"
    
    def test_init_with_custom_base_url(self):
        """Test initialization with custom base URL"""
        # Arrange
        base_url = "http://example.com:8080"
        
        # Act
        client = JoplinClient(base_url=base_url, token="test-token")
        
        # Assert
        assert client.base_url == "http://example.com:8080"
    
    def test_init_strips_trailing_slash(self):
        """Test initialization strips trailing slash from base URL"""
        # Arrange
        base_url = "http://localhost:41184/"
        
        # Act
        client = JoplinClient(base_url=base_url, token="test-token")
        
        # Assert
        assert client.base_url == "http://localhost:41184"
    
    @patch.dict(os.environ, {'JOPLIN_TOKEN': 'env-token-456'})
    def test_get_token_from_environment(self):
        """Test token retrieval from environment variable"""
        # Act
        client = JoplinClient()
        
        # Assert
        assert client.token == "env-token-456"
    
    def test_get_token_from_file(self):
        """Test token retrieval from local file"""
        # Arrange
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='-token.txt') as f:
            f.write("file-token-789")
            token_file = f.name
        
        try:
            with patch('src.joplin_client.os.path.join', return_value=token_file):
                # Act
                client = JoplinClient()
                
                # Assert
                assert client.token == "file-token-789"
        finally:
            os.unlink(token_file)
    
    @patch.dict(os.environ, {}, clear=True)
    @patch('src.joplin_client.os.path.exists', return_value=False)
    def test_get_token_none_available(self, mock_exists):
        """Test token retrieval when no token is available"""
        # Act
        client = JoplinClient()
        
        # Assert
        assert client.token is None


class TestJoplinClientRequests:
    """Test JoplinClient HTTP request handling"""
    
    @pytest.fixture
    def client(self):
        """Create JoplinClient instance for testing"""
        return JoplinClient(token="test-token")
    
    def test_ping_success(self, client):
        """Test successful ping to Joplin server"""
        # Arrange
        with patch.object(client, '_make_request', return_value="JoplinClipperServer"):
            # Act
            result = client.ping()
            
            # Assert
            assert result is True
    
    def test_ping_wrong_response(self, client):
        """Test ping with incorrect server response"""
        # Arrange
        with patch.object(client, '_make_request', return_value="Wrong Server"):
            # Act
            result = client.ping()
            
            # Assert
            assert result is False
    
    def test_get_notes_success(self, client):
        """Test getting notes successfully"""
        # Arrange
        sample_notes = {
            "items": [
                {"id": "note1", "title": "Test Note 1"},
                {"id": "note2", "title": "Test Note 2"}
            ]
        }
        with patch.object(client, '_make_request', return_value=sample_notes):
            # Act
            result = client.get_notes()
            
            # Assert
            assert len(result) == 2
            assert result[0]['id'] == 'note1'
    
    def test_create_note_success(self, client):
        """Test creating note successfully"""
        # Arrange
        note_data = {"id": "new-note", "title": "New Note"}
        with patch.object(client, '_make_request', return_value=note_data):
            # Act
            result = client.create_note("New Note", "Note content")
            
            # Assert
            assert result == note_data
    
    def test_delete_note_success(self, client):
        """Test successful note deletion"""
        # Arrange
        with patch.object(client, '_make_request', return_value=None):
            # Act
            result = client.delete_note("note1")
            
            # Assert
            assert result is True
    
    def test_delete_note_failure(self, client):
        """Test failed note deletion"""
        # Arrange
        with patch.object(client, '_make_request', side_effect=Exception("Delete failed")):
            # Act
            result = client.delete_note("note1")
            
            # Assert
            assert result is False


class TestJoplinClientSyncMethods:
    """Test JoplinClient sync-specific methods"""
    
    @pytest.fixture
    def client(self):
        return JoplinClient(token="test-token")
    
    def test_get_notes_in_folder(self, client):
        """Test getting notes in specific folder"""
        # Arrange
        folder_notes = {
            "items": [
                {"id": "note1", "title": "Note 1", "parent_id": "folder1"},
                {"id": "note2", "title": "Note 2", "parent_id": "folder1"}
            ]
        }
        with patch.object(client, '_make_request', return_value=folder_notes):
            # Act
            result = client.get_notes_in_folder("folder1")
            
            # Assert
            assert len(result) == 2
            client._make_request.assert_called_once_with(
                'GET', '/notes',
                params={
                    'limit': 1000,
                    'parent_id': 'folder1',
                    'fields': 'id,title,body,parent_id,created_time,updated_time,user_created_time,user_updated_time'
                }
            )
    
    def test_find_note_by_title_in_folder_found(self, client):
        """Test finding note by title in folder when it exists"""
        # Arrange
        folder_notes = [
            {"id": "note1", "title": "Target Note", "parent_id": "folder1"},
            {"id": "note2", "title": "Other Note", "parent_id": "folder1"}
        ]
        with patch.object(client, 'get_notes_in_folder', return_value=folder_notes):
            # Act
            result = client.find_note_by_title_in_folder("Target Note", "folder1")
            
            # Assert
            assert result is not None
            assert result['id'] == 'note1'
            assert result['title'] == 'Target Note'
    
    def test_find_note_by_title_in_folder_not_found(self, client):
        """Test finding note by title in folder when it doesn't exist"""
        # Arrange
        folder_notes = [
            {"id": "note1", "title": "Other Note", "parent_id": "folder1"}
        ]
        with patch.object(client, 'get_notes_in_folder', return_value=folder_notes):
            # Act
            result = client.find_note_by_title_in_folder("Nonexistent Note", "folder1")
            
            # Assert
            assert result is None
    
    def test_get_note_updated_time_success(self, client):
        """Test getting note updated time successfully"""
        # Arrange
        note_data = {"id": "note1", "updated_time": 1640995300000}
        with patch.object(client, 'get_note', return_value=note_data):
            # Act
            result = client.get_note_updated_time("note1")
            
            # Assert
            assert result == 1640995300000
            client.get_note.assert_called_once_with("note1", include_body=False)
    
    def test_get_note_updated_time_failure(self, client):
        """Test getting note updated time with failure"""
        # Arrange
        with patch.object(client, 'get_note', side_effect=Exception("API error")):
            # Act
            result = client.get_note_updated_time("note1")
            
            # Assert
            assert result is None
    
    def test_sync_note_content_no_change(self, client):
        """Test sync note content when no change is needed"""
        # Arrange
        current_note = {"id": "note1", "title": "Same Title", "body": "Same Body"}
        with patch.object(client, 'get_note', return_value=current_note):
            # Act
            result = client.sync_note_content("note1", "Same Title", "Same Body")
            
            # Assert
            assert result is True
            # update_note should not be called
            client.get_note.assert_called_once_with("note1", include_body=True)
    
    def test_sync_note_content_with_change(self, client):
        """Test sync note content when change is needed"""
        # Arrange
        current_note = {"id": "note1", "title": "Old Title", "body": "Old Body"}
        updated_note = {"id": "note1", "title": "New Title", "body": "New Body"}
        
        with patch.object(client, 'get_note', return_value=current_note), \
             patch.object(client, 'update_note', return_value=updated_note):
            
            # Act
            result = client.sync_note_content("note1", "New Title", "New Body")
            
            # Assert
            assert result is True
            client.update_note.assert_called_once_with("note1", title="New Title", body="New Body")
    
    def test_sync_note_content_error(self, client):
        """Test sync note content with error"""
        # Arrange
        with patch.object(client, 'get_note', side_effect=Exception("API error")):
            # Act
            result = client.sync_note_content("note1", "Title", "Body")
            
            # Assert
            assert result is False
    
    def test_delete_notes_bulk_mixed_results(self, client):
        """Test bulk delete with mixed success/failure results"""
        # Arrange
        note_ids = ["note1", "note2", "note3"]
        
        def mock_delete_note(note_id):
            return note_id in ["note1", "note3"]  # note2 fails
        
        with patch.object(client, 'delete_note', side_effect=mock_delete_note):
            # Act
            successful, failed = client.delete_notes_bulk(note_ids)
            
            # Assert
            assert successful == ["note1", "note3"]
            assert failed == ["note2"]
            assert client.delete_note.call_count == 3