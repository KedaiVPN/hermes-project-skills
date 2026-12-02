#!/usr/bin/env python3
"""Fix octal escape sequences from SHC decryption.

When SHC binaries are decrypted, non-ASCII UTF-8 bytes appear as literal
octal escape strings like \342\224\200. This script converts them back
to actual UTF-8 characters (e.g., box-drawing chars).

Usage:
  python3 fix-octal-escapes.py <root-directory>

Processes all non-binary files recursively, including files inside .zip archives.
"""

import os
import re
import sys
import zipfile
import shutil
from pathlib import Path


def decode_octal_escapes(text):
    """Convert octal escape sequences to UTF-8 characters."""
    pattern = re.compile(r'(?:\\[0-7]{3})+')
    
    def replace_match(match):
        octals = [int(x, 8) for x in re.findall(r'\\([0-7]{3})', match.group(0))]
        try:
            return bytes(octals).decode('utf-8')
        except UnicodeDecodeError:
            return match.group(0)
    
    return pattern.sub(replace_match, text)


def fix_plaintext_files(root_dir):
    """Fix octal escapes in all plaintext files."""
    fixed_count = 0
    for dirpath, dirnames, filenames in os.walk(root_dir):
        # Skip git and other hidden directories
        dirnames[:] = [d for d in dirnames if not d.startswith('.')]
        
        for filename in filenames:
            if filename.endswith(('.zip', '.bak', '.bin')):
                continue
            
            filepath = os.path.join(dirpath, filename)
            try:
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                
                fixed_content = decode_octal_escapes(content)
                if fixed_content != content:
                    with open(filepath, 'w', encoding='utf-8') as f:
                        f.write(fixed_content)
                    fixed_count += 1
                    print(f'Fixed: {os.path.relpath(filepath, root_dir)}')
            except (OSError, IOError):
                pass
    
    return fixed_count


def fix_zip_files(root_dir):
    """Fix octal escapes inside .zip archives."""
    fixed_zips = 0
    for dirpath, dirnames, filenames in os.walk(root_dir):
        dirnames[:] = [d for d in dirnames if not d.startswith('.')]
        
        for filename in filenames:
            if not filename.endswith('.zip'):
                continue
            
            zip_path = os.path.join(dirpath, filename)
            extract_dir = zip_path + '.tmp'
            
            try:
                # Extract
                with zipfile.ZipFile(zip_path, 'r') as z:
                    z.extractall(extract_dir)
                
                # Fix files inside
                fixed_inside = 0
                for root, dirs, files in os.walk(extract_dir):
                    for fname in files:
                        fpath = os.path.join(root, fname)
                        try:
                            with open(fpath, 'r', encoding='utf-8', errors='ignore') as f:
                                content = f.read()
                            fixed = decode_octal_escapes(content)
                            if fixed != content:
                                with open(fpath, 'w', encoding='utf-8') as f:
                                    f.write(fixed)
                                fixed_inside += 1
                        except:
                            pass
                
                if fixed_inside > 0:
                    # Re-zip
                    os.remove(zip_path)
                    cwd = os.getcwd()
                    os.chdir(extract_dir)
                    os.system(f'zip -r {zip_path} . > /dev/null')
                    os.chdir(cwd)
                    fixed_zips += 1
                    print(f'Fixed {fixed_inside} files inside: {os.path.relpath(zip_path, root_dir)}')
                
                shutil.rmtree(extract_dir)
            except Exception as e:
                print(f'Error processing {zip_path}: {e}')
                if os.path.exists(extract_dir):
                    shutil.rmtree(extract_dir)
    
    return fixed_zips


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(f'Usage: {sys.argv[0]} <root-directory>')
        sys.exit(1)
    
    root = sys.argv[1]
    if not os.path.isdir(root):
        print(f'Error: {root} is not a directory')
        sys.exit(1)
    
    plaintext_fixed = fix_plaintext_files(root)
    zip_fixed = fix_zip_files(root)
    
    print(f'\nTotal: {plaintext_fixed} plaintext files, {zip_fixed} zip archives fixed')
