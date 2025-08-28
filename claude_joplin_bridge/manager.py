#!/usr/bin/env python3
"""
Claude-Joplin Bridge Manager
Complete Joplin management system with CLI interface
"""

import sys
import os

# CRITICAL: Fix Windows encoding issues at import time
if sys.platform == "win32":
    os.environ['PYTHONUTF8'] = '1'
    os.environ['PYTHONIOENCODING'] = 'utf-8'

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress
from rich.prompt import Prompt, Confirm
from rich import print as rprint
from typing import List, Dict, Any, Optional
import json
from datetime import datetime, timedelta
import re
import glob
import pathlib
import time

try:
    from .joplin_client import JoplinClient, safe_print
    from .sync_manager import SyncManager, SyncState, FileState
except ImportError:
    # Fallback for backward compatibility
    try:
        from joplin_client import JoplinClient, safe_print
        from sync_manager import SyncManager, SyncState, FileState
    except ImportError:
        print("Error: Could not import required modules.")
        sys.exit(1)

# Initialize Rich console
console = Console()

class JoplinManager:
    """Complete Joplin management system"""
    
    def __init__(self):
        self.config = self.load_config()
        self.client = JoplinClient(
            base_url=self.config['joplin']['base_url'],
            token=self.config['joplin'].get('token')
        )
        self.sync_manager = SyncManager()
        
    def load_config(self) -> Dict[str, Any]:
        """Load configuration with defaults"""
        default_config = {
            "joplin": {
                "base_url": "http://localhost:41184",
                "timeout": 30
            },
            "display": {
                "theme": "dark",
                "page_size": 20,
                "date_format": "%Y-%m-%d %H:%M"
            },
            "automation": {
                "auto_tag": True,
                "backup_retention": 30
            }
        }
        
        config_file = "config/config.json"
        if os.path.exists(config_file):
            try:
                with open(config_file, 'r') as f:
                    user_config = json.load(f)
                    # Merge with defaults
                    for key, value in user_config.items():
                        if key in default_config and isinstance(value, dict):
                            default_config[key].update(value)
                        else:
                            default_config[key] = value
            except Exception as e:
                console.print(f"[yellow]Warning: Could not load config: {e}[/yellow]")
        
        return default_config
    
    def check_connection(self) -> bool:
        """Check if Joplin is accessible"""
        if not self.client.ping():
            console.print("[red]Cannot connect to Joplin Web Clipper[/red]")
            console.print("[yellow]Make sure Joplin is running and Web Clipper is enabled[/yellow]")
            return False
        return True
    
    def sync_folder_with_joplin(self, folder_path: str, joplin_folder_name: str, 
                               extensions: List[str] = None, dry_run: bool = False) -> Dict[str, Any]:
        """Synchronize a local folder with a Joplin folder"""
        
        # Validate folder path
        folder_path = os.path.abspath(folder_path)
        if not os.path.exists(folder_path):
            return {"success": False, "error": f"Folder not found: {folder_path}"}
        
        # Find or create Joplin folder
        folders = self.client.get_folders()
        joplin_folder = next((f for f in folders if f['title'] == joplin_folder_name), None)
        
        if not joplin_folder:
            if dry_run:
                return {"success": False, "error": f"Folder '{joplin_folder_name}' not found (dry run)"}
            joplin_folder = self.client.create_folder(joplin_folder_name)
            if not joplin_folder:
                return {"success": False, "error": f"Could not create folder '{joplin_folder_name}'"}
        
        joplin_folder_id = joplin_folder['id']
        
        # Load existing sync state
        sync_state = self.sync_manager.load_sync_state(folder_path)
        
        # Scan current folder state
        current_files = self.sync_manager.scan_folder(folder_path, extensions)
        
        # Detect changes
        new_files, modified_files, deleted_files = self.sync_manager.detect_changes(
            current_files, sync_state
        )
        
        # Get current Joplin notes for bidirectional sync
        joplin_notes = self.client.get_notes_in_folder(joplin_folder_id)
        joplin_notes_by_title = {note['title']: note for note in joplin_notes}
        
        results = {
            "success": True,
            "folder_path": folder_path,
            "joplin_folder": joplin_folder_name,
            "new_files": len(new_files),
            "modified_files": len(modified_files),
            "deleted_files": len(deleted_files),
            "actions": [],
            "errors": []
        }
        
        if dry_run:
            results["dry_run"] = True
            results["actions"] = list(new_files | modified_files)
            return results
        
        # Process new files
        for file_path in new_files:
            full_path = os.path.join(folder_path, file_path)
            try:
                with open(full_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                title = os.path.splitext(os.path.basename(file_path))[0]
                note = self.client.create_note(title, content, joplin_folder_id)
                
                if note:
                    current_files[file_path].joplin_id = note['id']
                    current_files[file_path].joplin_updated_time = note.get('updated_time')
                    current_files[file_path].last_sync_time = time.time()
                    results["actions"].append(f"Created: {file_path}")
                else:
                    results["errors"].append(f"Failed to create note for: {file_path}")
                    
            except Exception as e:
                results["errors"].append(f"Error processing {file_path}: {str(e)}")
        
        # Process modified files
        for file_path in modified_files:
            full_path = os.path.join(folder_path, file_path)
            try:
                with open(full_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                title = os.path.splitext(os.path.basename(file_path))[0]
                file_state = current_files[file_path]
                
                if file_state.joplin_id:
                    # Check for conflicts
                    joplin_time = self.client.get_note_updated_time(file_state.joplin_id)
                    if joplin_time and self.sync_manager.should_sync_from_joplin(file_state, joplin_time):
                        # Joplin version is newer, update local file
                        joplin_note = self.client.get_note(file_state.joplin_id)
                        with open(full_path, 'w', encoding='utf-8') as f:
                            f.write(joplin_note['body'])
                        results["actions"].append(f"Updated from Joplin: {file_path}")
                    else:
                        # Local version is newer, update Joplin
                        if self.client.sync_note_content(file_state.joplin_id, title, content):
                            results["actions"].append(f"Updated in Joplin: {file_path}")
                        else:
                            results["errors"].append(f"Failed to update note: {file_path}")
                else:
                    # Find by title or create new
                    existing_note = joplin_notes_by_title.get(title)
                    if existing_note:
                        file_state.joplin_id = existing_note['id']
                        if self.client.sync_note_content(existing_note['id'], title, content):
                            results["actions"].append(f"Linked and updated: {file_path}")
                        else:
                            results["errors"].append(f"Failed to update existing note: {file_path}")
                    else:
                        # Create new note
                        note = self.client.create_note(title, content, joplin_folder_id)
                        if note:
                            file_state.joplin_id = note['id']
                            results["actions"].append(f"Created new note: {file_path}")
                
                file_state.last_sync_time = time.time()
                        
            except Exception as e:
                results["errors"].append(f"Error syncing {file_path}: {str(e)}")
        
        # Process deleted files
        if sync_state:
            for file_path in deleted_files:
                file_state = sync_state.files.get(file_path)
                if file_state and file_state.joplin_id:
                    if self.client.delete_note(file_state.joplin_id):
                        results["actions"].append(f"Deleted from Joplin: {file_path}")
                    else:
                        results["errors"].append(f"Failed to delete note: {file_path}")
        
        # Process reverse sync: Joplin notes → local files
        if not dry_run:
            # Find Joplin notes that don't have corresponding local files
            local_file_titles = set()
            for file_path in current_files:
                title = os.path.splitext(os.path.basename(file_path))[0]
                local_file_titles.add(title)
            
            for note_title, note in joplin_notes_by_title.items():
                if note_title not in local_file_titles:
                    # This Joplin note doesn't have a corresponding local file
                    try:
                        # Get the full note content
                        full_note = self.client.get_note(note['id'], include_body=True)
                        
                        # Create local file
                        local_filename = f"{note_title}.md"
                        local_filepath = os.path.join(folder_path, local_filename)
                        
                        # Sanitize filename for security
                        safe_filename = os.path.basename(local_filename)
                        safe_filepath = os.path.join(folder_path, safe_filename)
                        
                        with open(safe_filepath, 'w', encoding='utf-8') as f:
                            f.write(full_note.get('body', ''))
                        
                        # Create file state for the new local file
                        new_file_state = self.sync_manager.get_file_state(safe_filepath)
                        new_file_state.joplin_id = note['id']
                        new_file_state.joplin_updated_time = note.get('updated_time')
                        new_file_state.last_sync_time = time.time()
                        
                        # Add to current files for state tracking
                        relative_path = os.path.relpath(safe_filepath, folder_path)
                        current_files[relative_path] = new_file_state
                        
                        results["actions"].append(f"Created from Joplin: {safe_filename}")
                        
                    except Exception as e:
                        results["errors"].append(f"Error creating local file for note '{note_title}': {str(e)}")
        
        # Update sync state
        new_sync_state = SyncState(
            folder_path=folder_path,
            joplin_folder_id=joplin_folder_id,
            joplin_folder_name=joplin_folder_name,
            last_sync_time=time.time(),
            files=current_files
        )
        
        self.sync_manager.save_sync_state(new_sync_state)
        
        return results

# CLI Commands
@click.group()
@click.pass_context
def cli(ctx):
    """Claude-Joplin Bridge - Complete Joplin Management System"""
    ctx.ensure_object(dict)
    ctx.obj['manager'] = JoplinManager()

@cli.command()
@click.option('--limit', '-l', default=20, help='Number of notes to show')
@click.option('--folder', '-f', help='Filter by folder name')
@click.pass_context
def list_notes(ctx, limit, folder):
    """List all notes with optional filtering"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    console.print("[bold blue]Listing Notes[/bold blue]")
    
    try:
        # Get notes
        notes = manager.client.get_notes(limit=limit)
        folders = {f['id']: f['title'] for f in manager.client.get_folders()}
        
        # Filter by folder if specified
        if folder:
            folder_id = None
            for fid, fname in folders.items():
                if folder.lower() in fname.lower():
                    folder_id = fid
                    break
            
            if folder_id:
                notes = [n for n in notes if n.get('parent_id') == folder_id]
                console.print(f"[yellow]Filtered by folder: {folders[folder_id]}[/yellow]")
        
        if not notes:
            console.print("[yellow]No notes found[/yellow]")
            return
        
        # Create table
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Title", style="cyan", no_wrap=False, max_width=50)
        table.add_column("Folder", style="green")
        table.add_column("Updated", style="dim")
        table.add_column("ID", style="dim", max_width=20)
        
        for note in notes:
            folder_name = folders.get(note.get('parent_id', ''), 'No Folder')
            updated = datetime.fromtimestamp(note.get('updated_time', 0) / 1000).strftime(
                manager.config['display']['date_format']
            )
            note_id = note['id'][:12] + "..." if len(note['id']) > 12 else note['id']
            
            table.add_row(
                note['title'][:47] + "..." if len(note['title']) > 50 else note['title'],
                folder_name,
                updated,
                note_id
            )
        
        console.print(table)
        console.print(f"\n[dim]Showing {len(notes)} notes[/dim]")
        
    except Exception as e:
        console.print(f"[red]Error listing notes: {e}[/red]")

@cli.command()
@click.argument('query')
@click.option('--limit', '-l', default=20, help='Number of results to show')
@click.pass_context
def search(ctx, query, limit):
    """Search notes by title and content"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    console.print(f"[bold blue]Searching for: '{query}'[/bold blue]")
    
    try:
        results = manager.client.search_notes(query, limit=limit)
        
        if not results:
            console.print("[yellow]No results found[/yellow]")
            return
        
        # Create table
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Title", style="cyan", no_wrap=False, max_width=50)
        table.add_column("Score", style="green")
        table.add_column("ID", style="dim", max_width=20)
        
        for result in results:
            note_id = result['id'][:12] + "..." if len(result['id']) > 12 else result['id']
            
            table.add_row(
                result['title'][:47] + "..." if len(result['title']) > 50 else result['title'],
                f"{result.get('score', 0):.2f}" if 'score' in result else "N/A",
                note_id
            )
        
        console.print(table)
        console.print(f"\n[dim]Found {len(results)} results[/dim]")
        
    except Exception as e:
        console.print(f"[red]Error searching notes: {e}[/red]")

@cli.command()
@click.argument('title')
@click.option('--body', '-b', default="", help='Note content')
@click.option('--folder', '-f', help='Folder name')
@click.option('--tags', '-t', help='Comma-separated tags')
@click.pass_context
def create(ctx, title, body, folder, tags):
    """Create a new note"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    console.print(f"[bold blue]Creating note: '{title}'[/bold blue]")
    
    try:
        # Find folder ID if specified
        parent_id = None
        if folder:
            folders = manager.client.get_folders()
            for f in folders:
                if folder.lower() in f['title'].lower():
                    parent_id = f['id']
                    console.print(f"[green]Found folder: {f['title']}[/green]")
                    break
            
            if not parent_id:
                console.print(f"[yellow]Folder '{folder}' not found, creating in root[/yellow]")
        
        # Parse tags
        tag_list = []
        if tags:
            tag_list = [tag.strip() for tag in tags.split(',')]
        
        # Create note
        note = manager.client.create_note(
            title=title,
            body=body,
            parent_id=parent_id,
            tags=tag_list
        )
        
        console.print(f"[green]Note created successfully![/green]")
        console.print(f"[dim]ID: {note['id']}[/dim]")
        
        if tag_list:
            console.print(f"[dim]Tags: {', '.join(tag_list)}[/dim]")
        
    except Exception as e:
        console.print(f"[red]Error creating note: {e}[/red]")

@cli.command()
@click.argument('note_id')
@click.pass_context
def show(ctx, note_id):
    """Show full note content"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    try:
        # Find note by partial ID or title
        notes = manager.client.get_notes(limit=100)
        note = None
        
        for n in notes:
            if note_id in n['id'] or note_id.lower() in n['title'].lower():
                note = manager.client.get_note(n['id'])
                break
        
        if not note:
            console.print(f"[red]Note not found: {note_id}[/red]")
            return
        
        # Get folder info
        folders = {f['id']: f['title'] for f in manager.client.get_folders()}
        folder_name = folders.get(note.get('parent_id', ''), 'No Folder')
        
        # Format timestamps
        created = datetime.fromtimestamp(note.get('created_time', 0) / 1000)
        updated = datetime.fromtimestamp(note.get('updated_time', 0) / 1000)
        
        # Create info panel
        info = f"""[bold]Title:[/bold] {note['title']}
[bold]Folder:[/bold] {folder_name}
[bold]Created:[/bold] {created.strftime(manager.config['display']['date_format'])}
[bold]Updated:[/bold] {updated.strftime(manager.config['display']['date_format'])}
[bold]ID:[/bold] {note['id']}"""
        
        console.print(Panel(info, title="Note Info", border_style="blue"))
        
        # Show content
        if note.get('body'):
            console.print(Panel(note['body'], title="Content", border_style="green"))
        else:
            console.print("[dim]No content[/dim]")
        
    except Exception as e:
        console.print(f"[red]Error showing note: {e}[/red]")

@cli.command()
@click.pass_context
def stats(ctx):
    """Show Joplin statistics"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    console.print("[bold blue]Joplin Statistics[/bold blue]")
    
    try:
        with Progress() as progress:
            task = progress.add_task("[cyan]Analyzing data...", total=100)
            
            # Get all data
            progress.update(task, advance=25)
            notes = manager.client.get_notes(limit=1000)
            
            progress.update(task, advance=25)
            folders = manager.client.get_folders()
            
            progress.update(task, advance=25)
            tags = manager.client.get_tags()
            
            progress.update(task, advance=25)
        
        # Basic stats
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Metric", style="cyan")
        table.add_column("Count", style="green", justify="right")
        
        table.add_row("Total Notes", str(len(notes)))
        table.add_row("Total Folders", str(len(folders)))
        table.add_row("Total Tags", str(len(tags)))
        
        # Calculate folder distribution
        folder_counts = {}
        folder_names = {f['id']: f['title'] for f in folders}
        
        for note in notes:
            folder_id = note.get('parent_id', 'root')
            folder_name = folder_names.get(folder_id, 'No Folder')
            folder_counts[folder_name] = folder_counts.get(folder_name, 0) + 1
        
        # Recent activity
        now = datetime.now()
        recent = len([n for n in notes if 
                     datetime.fromtimestamp(n.get('updated_time', 0) / 1000) > now - timedelta(days=7)])
        
        table.add_row("Updated this week", str(recent))
        
        console.print(table)
        
        # Folder distribution
        if folder_counts:
            console.print("\n[bold blue]Notes by Folder[/bold blue]")
            folder_table = Table(show_header=True, header_style="bold magenta")
            folder_table.add_column("Folder", style="cyan")
            folder_table.add_column("Notes", style="green", justify="right")
            
            for folder, count in sorted(folder_counts.items(), key=lambda x: x[1], reverse=True):
                folder_table.add_row(folder, str(count))
            
            console.print(folder_table)
        
    except Exception as e:
        console.print(f"[red]Error generating statistics: {e}[/red]")

@cli.command()
@click.pass_context  
def interactive(ctx):
    """Start interactive CLI mode"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    console.print(Panel.fit("Interactive Joplin Manager", style="bold blue"))
    console.print("Type 'help' for available commands or 'quit' to exit")
    
    while True:
        try:
            command = Prompt.ask("\n[bold cyan]joplin>[/bold cyan]").strip()
            
            if command.lower() in ['quit', 'exit', 'q']:
                console.print("[green]Goodbye![/green]")
                break
            elif command.lower() in ['help', 'h']:
                console.print("""
[bold]Available commands:[/bold]
• [cyan]list[/cyan] - List recent notes
• [cyan]search <query>[/cyan] - Search notes
• [cyan]show <id>[/cyan] - Show note content
• [cyan]stats[/cyan] - Show statistics
• [cyan]folders[/cyan] - List folders
• [cyan]quit[/cyan] - Exit interactive mode
                """)
            elif command.lower() == 'list':
                ctx.invoke(list_notes, limit=10)
            elif command.startswith('search '):
                query = command[7:]
                ctx.invoke(search, query=query, limit=10)
            elif command.startswith('show '):
                note_id = command[5:]
                ctx.invoke(show, note_id=note_id)
            elif command.lower() == 'stats':
                ctx.invoke(stats)
            elif command.lower() == 'folders':
                # Quick folder list
                folders = manager.client.get_folders()
                table = Table(show_header=True, header_style="bold magenta")
                table.add_column("Folder", style="cyan")
                table.add_column("ID", style="dim")
                
                for folder in folders:
                    table.add_row(folder['title'], folder['id'][:12] + "...")
                
                console.print(table)
            else:
                console.print(f"[red]Unknown command: {command}[/red]")
                console.print("Type 'help' for available commands")
                
        except KeyboardInterrupt:
            console.print("\n[green]Goodbye![/green]")
            break
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")

@cli.command()
@click.pass_context
def folders(ctx):
    """List all folders/notebooks"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    console.print("[bold blue]Joplin Folders[/bold blue]")
    
    try:
        folders = manager.client.get_folders()
        
        if not folders:
            console.print("[yellow]No folders found[/yellow]")
            return
        
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("Folder Name", style="cyan", no_wrap=False)
        table.add_column("ID", style="dim", max_width=20)
        table.add_column("Notes", style="green", justify="right")
        
        # Get note counts for each folder
        all_notes = manager.client.get_notes(limit=100)
        folder_counts = {}
        
        for note in all_notes:
            folder_id = note.get('parent_id', 'root')
            folder_counts[folder_id] = folder_counts.get(folder_id, 0) + 1
        
        for folder in folders:
            folder_id = folder['id']
            note_count = folder_counts.get(folder_id, 0)
            folder_id_short = folder_id[:12] + "..." if len(folder_id) > 12 else folder_id
            
            table.add_row(
                folder['title'],
                folder_id_short,
                str(note_count)
            )
        
        console.print(table)
        console.print(f"\n[dim]Total folders: {len(folders)}[/dim]")
        
    except Exception as e:
        console.print(f"[red]Error listing folders: {e}[/red]")

@cli.command()
@click.argument('folder_name')
@click.pass_context
def create_folder(ctx, folder_name):
    """Create a new folder/notebook"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    console.print(f"[bold blue]Creating folder: '{folder_name}'[/bold blue]")
    
    try:
        folder = manager.client.create_folder(folder_name)
        console.print(f"[green]Folder created successfully![/green]")
        console.print(f"[dim]ID: {folder['id']}[/dim]")
        
    except Exception as e:
        console.print(f"[red]Error creating folder: {e}[/red]")

@cli.command()
@click.argument('directory_path')
@click.option('--folder', '-f', help='Target Joplin folder name')
@click.option('--extensions', '-e', default='md,txt', help='File extensions to import (comma-separated)')
@click.option('--recursive', '-r', is_flag=True, help='Import subdirectories recursively')
@click.pass_context
def import_directory(ctx, directory_path, folder, extensions, recursive):
    """Import all files from a directory into Joplin notes"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    if not os.path.exists(directory_path):
        console.print(f"[red]Directory not found: {directory_path}[/red]")
        return
    
    console.print(f"[bold blue]Importing from: {directory_path}[/bold blue]")
    
    # Parse extensions
    ext_list = [ext.strip().lower() for ext in extensions.split(',')]
    
    # Find target folder
    parent_id = None
    if folder:
        folders = manager.client.get_folders()
        for f in folders:
            if folder.lower() in f['title'].lower():
                parent_id = f['id']
                console.print(f"[green]Target folder: {f['title']}[/green]")
                break
        
        if not parent_id:
            # Create the folder if it doesn't exist
            console.print(f"[yellow]Folder '{folder}' not found, creating it...[/yellow]")
            try:
                new_folder = manager.client.create_folder(folder)
                parent_id = new_folder['id']
                console.print(f"[green]Created folder: {folder}[/green]")
            except Exception as e:
                console.print(f"[red]Error creating folder: {e}[/red]")
                return
    
    try:
        # Find files to import
        files_to_import = []
        
        if recursive:
            pattern = f"{directory_path}/**/*"
            for file_path in glob.glob(pattern, recursive=True):
                if os.path.isfile(file_path):
                    ext = pathlib.Path(file_path).suffix[1:].lower()  # Remove the dot
                    if ext in ext_list:
                        files_to_import.append(file_path)
        else:
            for ext in ext_list:
                pattern = f"{directory_path}/*.{ext}"
                files_to_import.extend(glob.glob(pattern))
        
        if not files_to_import:
            console.print("[yellow]No matching files found[/yellow]")
            return
        
        console.print(f"[cyan]Found {len(files_to_import)} files to import[/cyan]")
        
        with Progress() as progress:
            task = progress.add_task("[cyan]Importing files...", total=len(files_to_import))
            
            imported_count = 0
            for file_path in files_to_import:
                try:
                    # Read file content with encoding fallback
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                    except UnicodeDecodeError:
                        # Try with fallback encoding for Windows compatibility
                        with open(file_path, 'r', encoding='latin-1', errors='replace') as f:
                            content = f.read()
                            console.print(f"[yellow]Warning: Used fallback encoding for {file_path}[/yellow]")
                    
                    # Generate note title from filename
                    title = pathlib.Path(file_path).stem
                    
                    # Create the note
                    note = manager.client.create_note(
                        title=title,
                        body=content,
                        parent_id=parent_id
                    )
                    
                    imported_count += 1
                    progress.update(task, advance=1)
                    
                except Exception as e:
                    console.print(f"[red]Error importing {file_path}: {e}[/red]")
                    progress.update(task, advance=1)
        
        console.print(f"[green]Successfully imported {imported_count}/{len(files_to_import)} files[/green]")
        
    except Exception as e:
        console.print(f"[red]Error during import: {e}[/red]")

@cli.command()
@click.argument('folder_name')
@click.argument('output_directory')
@click.pass_context
def export_folder(ctx, folder_name, output_directory):
    """Export all notes from a folder to local files"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    console.print(f"[bold blue]Exporting folder: '{folder_name}'[/bold blue]")
    
    try:
        # Find the folder
        folders = manager.client.get_folders()
        target_folder = None
        
        for folder in folders:
            if folder_name.lower() in folder['title'].lower():
                target_folder = folder
                console.print(f"[green]Found folder: {folder['title']}[/green]")
                break
        
        if not target_folder:
            console.print(f"[red]Folder not found: {folder_name}[/red]")
            return
        
        # Create output directory
        os.makedirs(output_directory, exist_ok=True)
        
        # Get notes in this folder
        all_notes = manager.client.get_notes(limit=100)
        folder_notes = [n for n in all_notes if n.get('parent_id') == target_folder['id']]
        
        if not folder_notes:
            console.print("[yellow]No notes found in this folder[/yellow]")
            return
        
        console.print(f"[cyan]Exporting {len(folder_notes)} notes...[/cyan]")
        
        with Progress() as progress:
            task = progress.add_task("[cyan]Exporting notes...", total=len(folder_notes))
            
            exported_count = 0
            for note in folder_notes:
                try:
                    # Get full note content
                    full_note = manager.client.get_note(note['id'])
                    
                    # Clean filename (security: prevent path traversal)
                    safe_title = re.sub(r'[<>:"/\\|?*]', '_', note['title'])
                    safe_title = safe_title.replace('..', '_')  # Prevent path traversal
                    safe_title = safe_title.strip('. ')  # Remove leading/trailing dots and spaces
                    filename = f"{safe_title}.md"
                    filepath = os.path.join(output_directory, os.path.basename(filename))  # Extra safety
                    
                    # Write to file
                    with open(filepath, 'w', encoding='utf-8') as f:
                        f.write(f"# {note['title']}\n\n")
                        if full_note.get('body'):
                            f.write(full_note['body'])
                    
                    exported_count += 1
                    progress.update(task, advance=1)
                    
                except Exception as e:
                    console.print(f"[red]Error exporting {note['title']}: {e}[/red]")
                    progress.update(task, advance=1)
        
        console.print(f"[green]Successfully exported {exported_count}/{len(folder_notes)} notes to {output_directory}[/green]")
        
    except Exception as e:
        console.print(f"[red]Error during export: {e}[/red]")

@cli.command()
@click.argument('source_note_id')
@click.argument('target_folder_name')
@click.pass_context
def move_note(ctx, source_note_id, target_folder_name):
    """Move a note to a different folder"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    try:
        # Find the note (allow partial ID)
        notes = manager.client.get_notes(limit=100)
        source_note = None
        
        for note in notes:
            if source_note_id in note['id'] or source_note_id.lower() in note['title'].lower():
                source_note = note
                break
        
        if not source_note:
            console.print(f"[red]Note not found: {source_note_id}[/red]")
            return
        
        # Find target folder
        folders = manager.client.get_folders()
        target_folder = None
        
        for folder in folders:
            if target_folder_name.lower() in folder['title'].lower():
                target_folder = folder
                break
        
        if not target_folder:
            console.print(f"[red]Folder not found: {target_folder_name}[/red]")
            return
        
        console.print(f"[cyan]Moving '{source_note['title']}' to '{target_folder['title']}'[/cyan]")
        
        # Update the note's parent folder
        updated_note = manager.client.update_note(
            source_note['id'],
            parent_id=target_folder['id']
        )
        
        console.print(f"[green]Note moved successfully![/green]")
        
    except Exception as e:
        console.print(f"[red]Error moving note: {e}[/red]")

@cli.command()
@click.argument('note_ids', nargs=-1)
@click.option('--confirm', is_flag=True, help='Skip confirmation prompt')
@click.pass_context
def delete_notes(ctx, note_ids, confirm):
    """Delete multiple notes (supports partial IDs)"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    if not note_ids:
        console.print("[red]Please provide at least one note ID[/red]")
        return
    
    try:
        # Find all matching notes
        all_notes = manager.client.get_notes(limit=100)
        notes_to_delete = []
        seen_ids = set()
        
        for note_id in note_ids:
            for note in all_notes:
                if (note_id in note['id'] or note_id.lower() in note['title'].lower()) and note['id'] not in seen_ids:
                    notes_to_delete.append(note)
                    seen_ids.add(note['id'])
                    break
        
        if not notes_to_delete:
            console.print("[red]No matching notes found[/red]")
            return
        
        # Show what will be deleted
        table = Table(show_header=True, header_style="bold red")
        table.add_column("Title", style="cyan")
        table.add_column("ID", style="dim")
        
        for note in notes_to_delete:
            table.add_row(note['title'], note['id'][:12] + "...")
        
        console.print(f"[bold red]Notes to be deleted:[/bold red]")
        console.print(table)
        
        if not confirm:
            if not Confirm.ask(f"\n[bold]Delete {len(notes_to_delete)} notes?[/bold]"):
                console.print("[yellow]Operation cancelled[/yellow]")
                return
        
        # Delete the notes
        with Progress() as progress:
            task = progress.add_task("[red]Deleting notes...", total=len(notes_to_delete))
            
            deleted_count = 0
            for note in notes_to_delete:
                try:
                    manager.client.delete_note(note['id'])
                    deleted_count += 1
                    progress.update(task, advance=1)
                except Exception as e:
                    console.print(f"[red]Error deleting {note['title']}: {e}[/red]")
                    progress.update(task, advance=1)
        
        console.print(f"[green]Successfully deleted {deleted_count}/{len(notes_to_delete)} notes[/green]")
        
    except Exception as e:
        console.print(f"[red]Error during deletion: {e}[/red]")

@cli.command('sync-folder')
@click.argument('folder_path', type=click.Path(exists=True))
@click.argument('joplin_folder_name')
@click.option('--extensions', '-e', default='md,txt,rst', help='File extensions to sync (comma-separated)')
@click.option('--dry-run', '-n', is_flag=True, help='Show what would be synced without making changes')
@click.pass_context
def sync_folder(ctx, folder_path, joplin_folder_name, extensions, dry_run):
    """Synchronize a local folder with a Joplin folder (bidirectional)"""
    manager: JoplinManager = ctx.obj['manager']
    
    if not manager.check_connection():
        return
    
    # Parse extensions
    ext_list = [f".{ext.strip()}" for ext in extensions.split(',')]
    
    console.print(f"[bold blue]{'DRY RUN: ' if dry_run else ''}Syncing folder: {folder_path}[/bold blue]")
    console.print(f"[bold blue]Joplin folder: {joplin_folder_name}[/bold blue]")
    console.print(f"[blue]Extensions: {', '.join(ext_list)}[/blue]")
    
    if dry_run:
        console.print("[yellow]DRY RUN MODE - No changes will be made[/yellow]")
    
    try:
        with Progress() as progress:
            task = progress.add_task("[cyan]Analyzing files...", total=100)
            
            # Perform the sync
            results = manager.sync_folder_with_joplin(
                folder_path, 
                joplin_folder_name, 
                extensions=ext_list,
                dry_run=dry_run
            )
            
            progress.update(task, completed=100)
        
        if not results["success"]:
            console.print(f"[red]Sync failed: {results['error']}[/red]")
            return
        
        # Display results
        sync_panel = Panel.fit(
            f"[green]Sync {'Analysis' if dry_run else 'Complete'}[/green]\n\n"
            f"📁 Folder: {results['folder_path']}\n"
            f"📝 Joplin Folder: {results['joplin_folder']}\n"
            f"🆕 New files: {results['new_files']}\n"
            f"📝 Modified files: {results['modified_files']}\n"
            f"🗑️  Deleted files: {results['deleted_files']}\n"
            f"⚡ Total actions: {len(results['actions'])}\n"
            f"❌ Errors: {len(results['errors'])}",
            title="📊 Sync Results"
        )
        console.print(sync_panel)
        
        # Show actions performed
        if results["actions"]:
            console.print("\n[bold green]Actions {'that would be' if dry_run else ''} performed:[/bold green]")
            for action in results["actions"][:10]:  # Show first 10
                console.print(f"  • {action}")
            
            if len(results["actions"]) > 10:
                console.print(f"  ... and {len(results['actions']) - 10} more actions")
        
        # Show errors
        if results["errors"]:
            console.print("\n[bold red]Errors encountered:[/bold red]")
            for error in results["errors"]:
                console.print(f"  ❌ {error}")
        
        if dry_run and (results["new_files"] > 0 or results["modified_files"] > 0):
            console.print("\n[yellow]Run without --dry-run to perform the sync[/yellow]")
        elif not dry_run:
            console.print(f"\n[green]Sync completed! Use 'sync-folder {folder_path} {joplin_folder_name}' to sync again[/green]")
            
    except Exception as e:
        console.print(f"[red]Sync error: {e}[/red]")

def main():
    """Main entry point for the CLI application"""
    try:
        cli()
    except KeyboardInterrupt:
        console.print("\n[green]Goodbye![/green]")
    except Exception as e:
        console.print(f"[red]Unexpected error: {e}[/red]")
        sys.exit(1)


if __name__ == '__main__':
    main()