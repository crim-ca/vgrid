#!/usr/bin/env python3
"""
Changelog Update Script for VGrid

This script automatically fetches all GitHub releases for the vgrid project
and generates a complete changelog from them.
"""

import re
import sys
import requests
from datetime import datetime
from pathlib import Path

def fetch_github_releases(owner="thangqd", repo="vgrid"):
    """
    Fetch all GitHub releases for the repository.
    
    Args:
        owner (str): GitHub repository owner
        repo (str): GitHub repository name
    
    Returns:
        list: List of release data from GitHub API
    """
    url = f"https://api.github.com/repos/{owner}/{repo}/releases"
    
    try:
        response = requests.get(url)
        response.raise_for_status()
        releases = response.json()
        
        # Sort releases by published date (newest first)
        releases.sort(key=lambda x: x.get('published_at', ''), reverse=True)
        
        return releases
    except requests.RequestException as e:
        print(f"Error fetching releases: {e}")
        return []

def format_release_notes(release_data, previous_version=None):
    """
    Format GitHub release data into changelog entry.
    
    Args:
        release_data (dict): Release data from GitHub API
        previous_version (str): Previous version for comparison link
    
    Returns:
        str: Formatted changelog entry
    """
    version = release_data.get('tag_name', '').lstrip('v')
    published_at = release_data.get('published_at', '')
    body = release_data.get('body', '')
    
    # Parse date
    if published_at:
        try:
            date_obj = datetime.fromisoformat(published_at.replace('Z', '+00:00'))
            release_date = date_obj.strftime('%Y-%m-%d')
        except:
            release_date = published_at[:10]  # Fallback to first 10 chars
    else:
        release_date = "Unknown"
    
    # Format the entry
    entry = f"## [{version}] - {release_date}\n\n"
    
    if body:
        # Clean up the body text
        formatted_body = body.strip()
        
        # Replace GitHub PR links with markdown format
        pr_pattern = r"https://github\.com/thangqd/vgrid/pull/(\d+)"
        formatted_body = re.sub(pr_pattern, r"[#\1](https://github.com/thangqd/vgrid/pull/\1)", formatted_body)
        
        # Replace GitHub issue links
        issue_pattern = r"https://github\.com/thangqd/vgrid/issues/(\d+)"
        formatted_body = re.sub(issue_pattern, r"[#\1](https://github.com/thangqd/vgrid/issues/\1)", formatted_body)
        
        # Format headers
        formatted_body = formatted_body.replace("## What's Changed", "**What's Changed**")
        formatted_body = formatted_body.replace("## New Contributors", "**New Contributors**")
        
        entry += formatted_body
    else:
        entry += "No release notes provided.\n"
    
    # Add comparison link if we have a previous version
    if previous_version:
        entry += f"\n\n**Full Changelog**: [v{previous_version}...v{version}](https://github.com/thangqd/vgrid/compare/v{previous_version}...v{version})"
    
    return entry

def generate_complete_changelog(releases):
    """
    Generate a complete changelog from all releases.
    
    Args:
        releases (list): List of release data from GitHub API
    
    Returns:
        str: Complete changelog content
    """
    if not releases:
        return "# Changelog\n\nNo releases found."
    
    changelog = """# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- New features and improvements coming in the next release

### Changed
- Changes in existing functionality

### Deprecated
- Features that will be removed in upcoming releases

### Removed
- Features that have been removed

### Fixed
- Bug fixes

### Security
- Security vulnerability fixes

---

"""
    
    # Process each release
    previous_version = None
    for release in releases:
        version = release.get('tag_name', '').lstrip('v')
        if version:
            entry = format_release_notes(release, previous_version)
            changelog += entry + "\n\n---\n\n"
            previous_version = version
    
    # Add version history section
    changelog += "## Version History\n\n"
    for release in releases:
        version = release.get('tag_name', '').lstrip('v')
        published_at = release.get('published_at', '')
        if version and published_at:
            try:
                date_obj = datetime.fromisoformat(published_at.replace('Z', '+00:00'))
                release_date = date_obj.strftime('%Y-%m-%d')
            except:
                release_date = published_at[:10]
            
            # Get a brief description from the release
            body = release.get('body', '')
            if body:
                # Extract first line or first sentence
                lines = body.strip().split('\n')
                first_line = lines[0].strip()
                if first_line.startswith('##'):
                    # Skip headers, get next line
                    description = lines[1].strip() if len(lines) > 1 else "Release"
                else:
                    description = first_line
                
                # Truncate if too long
                if len(description) > 100:
                    description = description[:97] + "..."
            else:
                description = "Release"
            
            changelog += f"- **{version}** - {description} ({release_date})\n"
    
    changelog += "\n---\n\n"
    changelog += """## Contributing

When contributing to this project, please update this changelog by adding a new entry under the [Unreleased] section. Follow the format described in [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

### Changelog Entry Format

```markdown
## [Version] - YYYY-MM-DD

### Added
- New features

### Changed
- Changes in existing functionality

### Deprecated
- Features that will be removed

### Removed
- Removed features

### Fixed
- Bug fixes

### Security
- Security fixes
```

---

## Links

- [GitHub Repository](https://github.com/thangqd/vgrid)
- [PyPI Package](https://pypi.org/project/vgrid/)
- [Documentation](https://vgrid.vn)
- [Issues](https://github.com/thangqd/vgrid/issues)
- [Releases](https://github.com/thangqd/vgrid/releases)
"""
    
    return changelog

def main():
    """Main function to fetch releases and generate changelog."""
    print("Fetching GitHub releases for vgrid...")
    
    releases = fetch_github_releases()
    
    if not releases:
        print("No releases found or error occurred.")
        return
    
    print(f"Found {len(releases)} releases:")
    for release in releases:
        version = release.get('tag_name', 'Unknown')
        published_at = release.get('published_at', 'Unknown')
        print(f"  - {version} ({published_at[:10]})")
    
    # Generate complete changelog
    changelog_content = generate_complete_changelog(releases)
    
    # Write to changelog.md
    with open("changelog.md", "w", encoding='utf-8') as f:
        f.write(changelog_content)
    
    print(f"\nComplete changelog generated and saved to changelog.md")
    print(f"Total releases processed: {len(releases)}")

if __name__ == "__main__":
    main()
