"""
Claude-Joplin Bridge: Direct Joplin Web Clipper API Client
Windows Unicode Safe + Bug Fixed Version
"""

import sys
import os

# CRITICAL: Fix Windows encoding issues at import time
if sys.platform == "win32":
    os.environ['PYTHONUTF8'] = '1'
    os.environ['PYTHONIOENCODING'] = 'utf-8'

import requests
from typing import Dict, List, Optional, Any, Union, Tuple
import json
from datetime import datetime


def safe_print(text: str) -> None:
    """Print text safely on Windows consoles"""
    try:
        print(text)
    except UnicodeEncodeError:
        # Fallback to ASCII-safe version
        safe_text = text.encode('ascii', 'replace').decode('ascii')
        print(safe_text)


class JoplinClient:
    """Direct HTTP client for Joplin Web Clipper API"""
    
    def __init__(self, base_url: str = "http://localhost:41184", token: str = None):
        self.base_url = base_url.rstrip('/')
        self.token = self._get_token(token)
        self.session = requests.Session()
    
    def _get_token(self, token: str = None) -> str:
        """Get Joplin API token from various sources"""
        if token:
            return token
        
        # Try environment variable first
        env_token = os.getenv('JOPLIN_TOKEN')
        if env_token:
            return env_token
        
        # Try local token file
        token_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'joplin-token.txt')
        if os.path.exists(token_file):
            try:
                with open(token_file, 'r') as f:
                    return f.read().strip()
            except Exception:
                pass
        
        return None
        
    def _make_request(self, method: str, endpoint: str, json_response: bool = True, **kwargs) -> Union[Dict[str, Any], str]:
        """Make HTTP request to Joplin API"""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        params = kwargs.get('params', {})
        params['token'] = self.token
        kwargs['params'] = params
        
        try:
            response = self.session.request(method, url, **kwargs)
            response.raise_for_status()
            
            if json_response:
                return response.json() if response.content else {}
            else:
                return response.text
        except requests.RequestException as e:
            raise Exception(f"Joplin API error: {e}")
    
    def ping(self) -> bool:
        """Test connection to Joplin Web Clipper"""
        try:
            result = self._make_request('GET', '/ping', json_response=False)
            return result.strip() == "JoplinClipperServer"
        except:
            return False
    
    def get_notes(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get list of notes"""
        params = {'limit': limit}
        response = self._make_request('GET', '/notes', params=params)
        return response.get('items', [])
    
    def search_notes(self, query: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Search notes by title and content"""
        params = {'query': query, 'type': 'note', 'limit': limit}
        response = self._make_request('GET', '/search', params=params)
        return response.get('items', [])
    
    def get_note(self, note_id: str, include_body: bool = True) -> Dict[str, Any]:
        """Get specific note by ID with optional body content
        
        Args:
            note_id: The note ID to retrieve
            include_body: Whether to include note body content (default: True)
        """
        params = {}
        if include_body:
            # Explicitly request body field along with other common fields
            params['fields'] = 'id,title,body,parent_id,created_time,updated_time,user_created_time,user_updated_time'
        else:
            # Metadata only for performance
            params['fields'] = 'id,title,parent_id,created_time,updated_time'
        
        return self._make_request('GET', f'/notes/{note_id}', params=params)
    
    def create_note(self, title: str, body: str = "", parent_id: str = None, tags: List[str] = None) -> Dict[str, Any]:
        """Create new note"""
        data = {
            'title': title,
            'body': body,
        }
        if parent_id:
            data['parent_id'] = parent_id
            
        note = self._make_request('POST', '/notes', json=data)
        
        # Add tags if provided
        if tags and note.get('id'):
            for tag_name in tags:
                self.add_tag_to_note(note['id'], tag_name)
                
        return note
    
    def update_note(self, note_id: str, title: str = None, body: str = None, parent_id: str = None) -> Dict[str, Any]:
        """Update existing note"""
        data = {}
        if title is not None:
            data['title'] = title
        if body is not None:
            data['body'] = body
        if parent_id is not None:
            data['parent_id'] = parent_id
            
        return self._make_request('PUT', f'/notes/{note_id}', json=data)
    
    def delete_note(self, note_id: str) -> bool:
        """Delete note"""
        try:
            self._make_request('DELETE', f'/notes/{note_id}')
            return True
        except:
            return False
    
    def get_folders(self) -> List[Dict[str, Any]]:
        """Get list of folders"""
        response = self._make_request('GET', '/folders')
        return response.get('items', [])
    
    def create_folder(self, title: str, parent_id: str = None) -> Dict[str, Any]:
        """Create new folder"""
        data = {'title': title}
        if parent_id:
            data['parent_id'] = parent_id
        return self._make_request('POST', '/folders', json=data)
    
    def get_tags(self) -> List[Dict[str, Any]]:
        """Get list of tags"""
        response = self._make_request('GET', '/tags')
        return response.get('items', [])
    
    def create_tag(self, title: str) -> Dict[str, Any]:
        """Create new tag"""
        return self._make_request('POST', '/tags', json={'title': title})
    
    def add_tag_to_note(self, note_id: str, tag_name: str) -> bool:
        """Add tag to note"""
        try:
            # First, find or create the tag
            tags = self.get_tags()
            tag = next((t for t in tags if t['title'].lower() == tag_name.lower()), None)
            if not tag:
                tag = self.create_tag(tag_name)
            
            # Add tag to note
            self._make_request('POST', f'/tags/{tag["id"]}/notes', 
                             json={'id': note_id})
            return True
        except:
            return False
    
    def get_notes_in_folder(self, folder_id: str, limit: int = 1000) -> List[Dict[str, Any]]:
        """Get all notes in a specific folder with metadata for sync"""
        params = {
            'limit': limit,
            'parent_id': folder_id,
            'fields': 'id,title,body,parent_id,created_time,updated_time,user_created_time,user_updated_time'
        }
        response = self._make_request('GET', '/notes', params=params)
        return response.get('items', [])
    
    def find_note_by_title_in_folder(self, title: str, folder_id: str) -> Optional[Dict[str, Any]]:
        """Find note by title within a specific folder"""
        notes = self.get_notes_in_folder(folder_id)
        return next((note for note in notes if note['title'] == title), None)
    
    def get_note_updated_time(self, note_id: str) -> Optional[int]:
        """Get the updated timestamp of a note"""
        try:
            note = self.get_note(note_id, include_body=False)
            return note.get('updated_time')
        except:
            return None
    
    def sync_note_content(self, note_id: str, title: str, body: str) -> bool:
        """Update note content for sync (optimized for minimal changes)"""
        try:
            # Get current note to check if update is needed
            current_note = self.get_note(note_id, include_body=True)
            
            # Only update if content has actually changed
            if (current_note.get('title') == title and 
                current_note.get('body') == body):
                return True  # No update needed
            
            self.update_note(note_id, title=title, body=body)
            return True
        except:
            return False
    
    def delete_notes_bulk(self, note_ids: List[str]) -> Tuple[List[str], List[str]]:
        """Delete multiple notes and return success/failure lists"""
        successful = []
        failed = []
        
        for note_id in note_ids:
            if self.delete_note(note_id):
                successful.append(note_id)
            else:
                failed.append(note_id)
        
        return successful, failed


def main():
    """Simple CLI interface with Windows-safe output"""
    client = JoplinClient()
    
    if not client.ping():
        safe_print("[ERROR] Cannot connect to Joplin Web Clipper")
        safe_print("Make sure Joplin is running and Web Clipper is enabled")
        return
    
    safe_print("✅ Connected to Joplin Web Clipper")
    
    # Demo operations
    safe_print("\n📝 Recent Notes:")
    notes = client.get_notes(limit=5)
    for note in notes:
        safe_print(f"  • {note['title']}")
    
    safe_print(f"\n🔍 Searching for 'tower defense':")
    search_results = client.search_notes("tower defense")
    for note in search_results[:3]:
        safe_print(f"  • {note['title']}")
    
    safe_print(f"\n✨ Found {len(search_results)} total results")


if __name__ == "__main__":
    main()
